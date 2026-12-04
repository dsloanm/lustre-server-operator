# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""Lustre health-check unit tests."""

import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import ops
import pytest
import state
from errors import LustrePeerError, LustreStateError
from lustre_peer import LustrePeerAppData
from pytest_mock import MockerFixture
from state import CharmStatuses


class TestKernelModulesStatus:
    """Kernel module status tests."""

    @pytest.fixture(scope="function")
    def proc_modules_tmp(self, tmp_path: Path) -> Path:
        """Temporary /proc/modules file."""
        return tmp_path / "proc_modules"

    def test_both_modules_loaded(self, proc_modules_tmp: Path) -> None:
        """Both Lustre and LNet modules are loaded."""
        proc_modules_tmp.write_text("lustre 123 0\nlnet 456 0\nother 789 0\n")
        assert state._kernel_modules_check(modules_path=str(proc_modules_tmp)) is None

    def test_one_module_missing(self, proc_modules_tmp: Path) -> None:
        """One of the required modules is missing."""
        proc_modules_tmp.write_text("lustre 123 0\nother 789 0\n")

        with pytest.raises(LustreStateError) as e:
            state._kernel_modules_check(modules_path=str(proc_modules_tmp))
        assert e.value.status == ops.BlockedStatus(CharmStatuses.modules_missing(["lnet"]))

    @pytest.mark.parametrize("file_contents", ["other 789 0\n", "", "\n"])
    def test_both_modules_missing(self, proc_modules_tmp: Path, file_contents: str) -> None:
        """Both Lustre and LNet modules are missing."""
        proc_modules_tmp.write_text(file_contents)

        with pytest.raises(LustreStateError) as e:
            state._kernel_modules_check(modules_path=str(proc_modules_tmp))
        assert e.value.status == ops.BlockedStatus(
            CharmStatuses.modules_missing(["lnet", "lustre"])
        )

    def test_file_not_found(self) -> None:
        """Modules file not found."""
        modules_path = "/nonexistent/path"

        with pytest.raises(LustreStateError) as e:
            state._kernel_modules_check(modules_path=modules_path)
        assert e.value.status == ops.BlockedStatus(
            CharmStatuses.modules_path_failure(modules_path)
        )


class TestLustreVersionStatus:
    """Lustre kernel module and userspace utilities version consistency tests."""

    @pytest.fixture(scope="function")
    def module_version_tmp(self, tmp_path: Path) -> Path:
        """Temporary /sys/module/lustre/version file."""
        path = tmp_path / "version"
        path.write_text("2.17.58\n")
        return path

    @pytest.fixture(scope="function")
    def mock_mkfs_lustre(self, mocker: MockerFixture) -> MagicMock:
        """Mock `mkfs.lustre --version`."""
        return mocker.patch(
            "state.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=0, stdout="mkfs.lustre 2.17.58\n"
            ),
        )

    def test_versions_match(self, module_version_tmp: Path, mock_mkfs_lustre: MagicMock) -> None:
        """Kernel module and utilities report the same version."""
        assert state._lustre_version_check(module_version_path=str(module_version_tmp)) is None

    def test_versions_mismatch(
        self, module_version_tmp: Path, mock_mkfs_lustre: MagicMock
    ) -> None:
        """Kernel module and utilities from different releases are reported as a mismatch."""
        module_version_tmp.write_text("2.17.54\n")

        with pytest.raises(LustreStateError) as e:
            state._lustre_version_check(module_version_path=str(module_version_tmp))
        assert e.value.status == ops.BlockedStatus(
            CharmStatuses.version_mismatch("2.17.54", "2.17.58")
        )

    def test_module_version_file_missing(
        self, tmp_path: Path, mock_mkfs_lustre: MagicMock
    ) -> None:
        """Kernel module version file cannot be read."""
        with pytest.raises(LustreStateError) as e:
            state._lustre_version_check(module_version_path=str(tmp_path / "missing"))
        assert e.value.status == ops.BlockedStatus(CharmStatuses.UNKNOWN_MODULE_VERSION)

    @pytest.mark.parametrize(
        "error",
        [
            subprocess.CalledProcessError(1, "mkfs.lustre"),
            FileNotFoundError("mkfs.lustre"),
        ],
    )
    def test_utils_version_fails(
        self, module_version_tmp: Path, mock_mkfs_lustre: MagicMock, error: Exception
    ) -> None:
        """`mkfs.lustre --version` cannot be run or fails."""
        mock_mkfs_lustre.side_effect = error

        with pytest.raises(LustreStateError) as e:
            state._lustre_version_check(module_version_path=str(module_version_tmp))
        assert e.value.status == ops.BlockedStatus(CharmStatuses.UNKNOWN_UTILS_VERSION)


class TestExporterStatus:
    """lustrefs-exporter status tests."""

    def test_running(self, mocker: MockerFixture) -> None:
        """Exporter service is running."""
        mocker.patch("state.exporter.is_running", return_value=True)
        assert state._exporter_check() is None

    def test_not_running(self, mocker: MockerFixture) -> None:
        """Exporter service is not running."""
        mocker.patch("state.exporter.is_running", return_value=False)

        with pytest.raises(LustreStateError) as e:
            state._exporter_check()
        assert e.value.status == ops.BlockedStatus(CharmStatuses.EXPORTER_NOT_RUNNING)


class TestMountpointStatus:
    """Mountpoint status tests."""

    def test_healthy(self, mocker: MockerFixture) -> None:
        """Mountpoint exists and is mounted."""
        mocker.patch("pathlib.Path.exists", return_value=True)
        mocker.patch("pathlib.Path.is_mount", return_value=True)
        assert state._mountpoint_check(Path("/mnt/test")) is None

    def test_does_not_exist(self, mocker: MockerFixture) -> None:
        """Mountpoint does not exist."""
        mocker.patch("pathlib.Path.exists", return_value=False)
        mountpoint = Path("/mnt/test")

        with pytest.raises(LustreStateError) as e:
            state._mountpoint_check(mountpoint)
        assert e.value.status == ops.BlockedStatus(CharmStatuses.mountpoint_missing(mountpoint))

    def test_not_mounted(self, mocker: MockerFixture) -> None:
        """Mountpoint exists but is not mounted."""
        mocker.patch("pathlib.Path.exists", return_value=True)
        mocker.patch("pathlib.Path.is_mount", return_value=False)
        mountpoint = Path("/mnt/test")

        with pytest.raises(LustreStateError) as e:
            state._mountpoint_check(mountpoint)
        assert e.value.status == ops.BlockedStatus(
            CharmStatuses.mountpoint_not_mounted(mountpoint)
        )


class TestCommonStatus:
    """Common checks for all Lustre unit types."""

    def test_all_pass(self, mocker: MockerFixture) -> None:
        """All common checks pass, no status change."""
        mocker.patch("state._kernel_modules_check")
        mocker.patch("state._lustre_version_check")
        mocker.patch("state._exporter_check")
        data = LustrePeerAppData(mgs_unit_name="lustre/0", mgs_nids=["10.0.0.5@tcp"])
        assert state._common_check(data) is None

    def test_peer_data_missing(self) -> None:
        """Peer data is missing."""
        data = LustrePeerAppData(mgs_unit_name=None, mgs_nids=[])

        with pytest.raises(LustreStateError) as e:
            state._common_check(data)
        assert e.value.status == ops.WaitingStatus(CharmStatuses.WAITING_PEER_DATA)

    def test_kernel_modules_missing(self, mocker: MockerFixture) -> None:
        """One of the required modules is missing."""
        expected_status = ops.BlockedStatus("test modules missing status")
        mocker.patch("state._kernel_modules_check", side_effect=LustreStateError(expected_status))
        data = LustrePeerAppData(mgs_unit_name="lustre/0", mgs_nids=["10.0.0.5@tcp"])

        with pytest.raises(LustreStateError) as e:
            state._common_check(data)
        assert e.value.status == expected_status

    def test_lustre_version_mismatch(self, mocker: MockerFixture) -> None:
        """Kernel module and utilities version mismatch is propagated."""
        expected_status = ops.BlockedStatus(CharmStatuses.version_mismatch("2.17.54", "2.17.58"))
        mocker.patch("state._kernel_modules_check")
        mocker.patch("state._lustre_version_check", side_effect=LustreStateError(expected_status))
        data = LustrePeerAppData(mgs_unit_name="lustre/0", mgs_nids=["10.0.0.5@tcp"])

        with pytest.raises(LustreStateError) as e:
            state._common_check(data)
        assert e.value.status == expected_status

    def test_exporter_not_running(self, mocker: MockerFixture) -> None:
        """A stopped exporter is propagated."""
        mocker.patch("state._kernel_modules_check")
        mocker.patch("state._lustre_version_check")
        mocker.patch("state.exporter.is_running", return_value=False)
        data = LustrePeerAppData(mgs_unit_name="lustre/0", mgs_nids=["10.0.0.5@tcp"])

        with pytest.raises(LustreStateError) as e:
            state._common_check(data)
        assert e.value.status == ops.BlockedStatus(CharmStatuses.EXPORTER_NOT_RUNNING)


class TestMgsMdsStatus:
    """Checks specific to MGS+MDS units."""

    def test_mgsmds_unhealthy(self, mocker: MockerFixture) -> None:
        """One of the MGS+MDS checks fails."""
        expected_status = ops.BlockedStatus("test mgsmds unhealthy status")
        mocker.patch("state._mountpoint_check", side_effect=LustreStateError(expected_status))
        with pytest.raises(LustreStateError) as e:
            state._mgs_mds_check()
        assert e.value.status == expected_status


class TestOssStatus:
    """Checks specific to OSS units."""

    def test_osts_healthy(self, mocker: MockerFixture, tmp_path: Path) -> None:
        """All OST checks pass."""
        (tmp_path / "ost0").mkdir()
        mocker.patch("state._mountpoint_check")
        assert state._oss_check(mount_directory=str(tmp_path)) is None

    def test_one_ost_unhealthy(self, mocker: MockerFixture, tmp_path: Path) -> None:
        """One OST's checks fails."""
        (tmp_path / "ost0").mkdir()
        (tmp_path / "ost1").mkdir()

        expected_status = ops.BlockedStatus("test ost1 unhealthy status")

        def _mock_mountpoint_status(mp):
            if mp.name == "ost1":
                raise LustreStateError(expected_status)
            return None

        mocker.patch("state._mountpoint_check", side_effect=_mock_mountpoint_status)

        with pytest.raises(LustreStateError) as e:
            state._oss_check(mount_directory=str(tmp_path))
        assert e.value.status == expected_status

    def test_no_osts_exist(self, mocker: MockerFixture, tmp_path: Path) -> None:
        """No OST mountpoints exist."""
        expected_status = ops.BlockedStatus(
            CharmStatuses.osts_missing(mount_directory=str(tmp_path))
        )

        with pytest.raises(LustreStateError) as e:
            state._oss_check(mount_directory=str(tmp_path))
        assert e.value.status == expected_status


class TestCheckLustre:
    """Tests for top-level check_lustre."""

    @pytest.fixture(scope="function")
    def mock_charm(self, mocker: MockerFixture) -> MagicMock:
        """Mock charm with unit and peer data."""
        charm = mocker.MagicMock()
        charm.unit.status = ops.ActiveStatus()
        data = LustrePeerAppData(mgs_unit_name="lustre/0", mgs_nids=["10.0.0.5@tcp"])
        charm.peers.get_app_data.return_value = data
        return charm

    @pytest.fixture(scope="function")
    def mgs_mds_unit(self, mocker: MockerFixture, mock_charm: MagicMock) -> MagicMock:
        """Mock charm configured as the MGS+MDS unit with common checks passing."""
        mock_charm.model.unit.name = "lustre/0"
        mocker.patch("state._common_check", return_value=None)
        return mock_charm

    @pytest.fixture(scope="function")
    def oss_unit(self, mocker: MockerFixture, mock_charm: MagicMock) -> MagicMock:
        """Mock charm configured as an OSS unit with common checks passing."""
        mock_charm.model.unit.name = "lustre/1"
        mocker.patch("state._common_check", return_value=None)
        return mock_charm

    @pytest.fixture(scope="function")
    def existing_blocked(self, mock_charm: MagicMock) -> ops.BlockedStatus:
        """Set mock charm to an existing BlockedStatus and return that status."""
        existing = ops.BlockedStatus("existing error")
        mock_charm.unit.status = existing
        return existing

    def test_mgs_mds_healthy(self, mocker: MockerFixture, mgs_mds_unit: MagicMock) -> None:
        """MGS+MDS unit, all checks pass."""
        mocker.patch("state._mgs_mds_check", return_value=None)

        result = state.check_lustre(mgs_mds_unit)
        assert result == ops.ActiveStatus(CharmStatuses.MGS_MDS_READY)

    def test_oss_healthy(self, mocker: MockerFixture, oss_unit: MagicMock) -> None:
        """OSS unit, all checks pass."""
        mocker.patch("state._oss_check", return_value=None)

        result = state.check_lustre(oss_unit)
        assert result == ops.ActiveStatus(CharmStatuses.OSS_READY)

    def test_peer_error(self, mock_charm: MagicMock) -> None:
        """Peer data retrieval fails."""
        mock_charm.peers.get_app_data.side_effect = LustrePeerError()

        result = state.check_lustre(mock_charm)
        assert result == ops.BlockedStatus(CharmStatuses.FAILED_PEER_DATA)

    def test_peer_error_preserve_existing(
        self, existing_blocked: ops.BlockedStatus, mock_charm: MagicMock
    ) -> None:
        """When peer data retrieval fails and unit already Blocked, keep existing status."""
        mock_charm.peers.get_app_data.side_effect = LustrePeerError()

        result = state.check_lustre(mock_charm)
        assert result is existing_blocked

    def test_common_error_preserve_existing(
        self, mocker: MockerFixture, existing_blocked: ops.BlockedStatus, mock_charm: MagicMock
    ) -> None:
        """When common checks fail and unit already Blocked, keep existing status."""
        mocker.patch("state._common_check", side_effect=LustreStateError(ops.WaitingStatus()))

        result = state.check_lustre(mock_charm)
        assert result is existing_blocked

    def test_mgs_mds_error_preserve_existing(
        self, mocker: MockerFixture, mgs_mds_unit: MagicMock, existing_blocked: ops.BlockedStatus
    ) -> None:
        """When a check fails and unit was Blocked, keep existing status."""
        mocker.patch(
            "state._mgs_mds_check", side_effect=LustreStateError(ops.BlockedStatus("new"))
        )

        result = state.check_lustre(mgs_mds_unit)
        assert result is existing_blocked

    def test_mgs_mds_clears_blocked_when_all_healthy(
        self, mocker: MockerFixture, mgs_mds_unit: MagicMock, existing_blocked: ops.BlockedStatus
    ) -> None:
        """When checks pass and unit was Blocked, clear to ActiveStatus."""
        mocker.patch("state._mgs_mds_check", return_value=None)

        result = state.check_lustre(mgs_mds_unit)
        assert result == ops.ActiveStatus(CharmStatuses.MGS_MDS_READY)
