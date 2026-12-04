# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""lustrefs-exporter management unit tests."""

import subprocess
from pathlib import Path
from unittest.mock import MagicMock

import exporter
import pytest
from charmlibs.systemd import SystemdError
from constants import APT_GET_EXECUTABLE, LUSTREFS_EXPORTER_DEB, LUSTREFS_EXPORTER_SERVICE
from errors import LustreExporterError
from pytest_mock import MockerFixture

CHARM_DIR = Path("/var/lib/juju/agents/unit-lustre-0/charm")


@pytest.fixture(scope="function")
def mock_run(mocker: MockerFixture) -> MagicMock:
    """Mock subprocess.run."""
    return mocker.patch("exporter.subprocess.run", autospec=True)


@pytest.fixture(scope="function")
def mock_service_enable(mocker: MockerFixture) -> MagicMock:
    """Mock systemd service enable."""
    return mocker.patch("exporter.service_enable", autospec=True)


@pytest.fixture(scope="function")
def mock_service_start(mocker: MockerFixture) -> MagicMock:
    """Mock systemd service start."""
    return mocker.patch("exporter.service_start", autospec=True)


class TestInstall:
    """Exporter install tests."""

    def test_success(
        self, mock_run: MagicMock, mock_service_enable: MagicMock, mock_service_start: MagicMock
    ) -> None:
        """The bundled deb is installed with apt-get and the service is enabled and started."""
        exporter.install(CHARM_DIR)

        mock_run.assert_called_once()
        args, kwargs = mock_run.call_args
        assert args[0] == [
            APT_GET_EXECUTABLE,
            "install",
            "-y",
            str(CHARM_DIR / LUSTREFS_EXPORTER_DEB),
        ]
        assert kwargs["check"] is True
        assert kwargs["env"]["DEBIAN_FRONTEND"] == "noninteractive"
        mock_service_enable.assert_called_once_with(LUSTREFS_EXPORTER_SERVICE)
        mock_service_start.assert_called_once_with(LUSTREFS_EXPORTER_SERVICE)

    @pytest.mark.parametrize(
        "error",
        [
            subprocess.CalledProcessError(100, "apt-get", stderr="E: unable to locate"),
            FileNotFoundError(APT_GET_EXECUTABLE),
        ],
    )
    def test_apt_get_fails(
        self,
        mock_run: MagicMock,
        mock_service_enable: MagicMock,
        mock_service_start: MagicMock,
        error: Exception,
    ) -> None:
        """A failed or missing apt-get raises LustreExporterError without starting the service."""
        mock_run.side_effect = error

        with pytest.raises(LustreExporterError):
            exporter.install(CHARM_DIR)
        mock_service_enable.assert_not_called()
        mock_service_start.assert_not_called()

    def test_service_start_fails(
        self, mock_run: MagicMock, mock_service_enable: MagicMock, mock_service_start: MagicMock
    ) -> None:
        """A systemd failure starting the service raises LustreExporterError."""
        mock_service_start.side_effect = SystemdError("start failed")

        with pytest.raises(LustreExporterError):
            exporter.install(CHARM_DIR)


class TestIsRunning:
    """Exporter service state tests."""

    @pytest.mark.parametrize("running", [True, False])
    def test_is_running(self, mocker: MockerFixture, running: bool) -> None:
        """The systemd service state is reported."""
        mock_running = mocker.patch("exporter.service_running", return_value=running)

        assert exporter.is_running() is running
        mock_running.assert_called_once_with(LUSTREFS_EXPORTER_SERVICE)
