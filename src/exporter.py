#!/usr/bin/env python3
# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""Manage the lustrefs-exporter Prometheus exporter.

All knowledge of how the exporter is installed is kept in this module so the bundled deb can be
swapped for the published lustrefs-exporter snap without changing the charm.
"""

import logging
import os
import subprocess
from pathlib import Path

from charmlibs.systemd import SystemdError, service_enable, service_running, service_start
from constants import APT_GET_EXECUTABLE, LUSTREFS_EXPORTER_DEB, LUSTREFS_EXPORTER_SERVICE
from errors import LustreExporterError

_logger = logging.getLogger(__name__)


def install(charm_dir: Path) -> None:
    """Install the exporter and ensure its service is enabled and running. Idempotent.

    Args:
        charm_dir: The charm directory containing the bundled exporter deb.

    Raises:
        LustreExporterError: If installing or starting the exporter fails.
    """
    deb = charm_dir / LUSTREFS_EXPORTER_DEB
    _logger.info("installing lustrefs-exporter from %s", deb)
    try:
        subprocess.run(
            [APT_GET_EXECUTABLE, "install", "-y", str(deb)],
            check=True,
            capture_output=True,
            text=True,
            env={**os.environ, "DEBIAN_FRONTEND": "noninteractive"},
        )
    except subprocess.CalledProcessError as e:
        raise LustreExporterError(
            f"failed to install lustrefs-exporter from {deb}: {e.stderr.strip()}"
        ) from e
    except OSError as e:
        raise LustreExporterError(f"failed to install lustrefs-exporter from {deb}") from e

    try:
        service_enable(LUSTREFS_EXPORTER_SERVICE)
        service_start(LUSTREFS_EXPORTER_SERVICE)
    except SystemdError as e:
        raise LustreExporterError(f"failed to start {LUSTREFS_EXPORTER_SERVICE}") from e


def is_running() -> bool:
    """Return True if the exporter service is active, False otherwise."""
    return service_running(LUSTREFS_EXPORTER_SERVICE)
