#!/usr/bin/env python3
# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""Constants used within the charm."""

from pathlib import Path

COS_AGENT_RELATION = "cos-agent"
FILESYSTEM_RELATION = "filesystem"
FILESYSTEM_PEER_RELATION = "filesystem-peer"

LUSTRE_FSNAME = "lustrefs"
LUSTRE_MGS_MDT_DATASET_PREFIX = "mgsmdt"
LUSTRE_MGS_MDT_MOUNTPOINT = Path("/mnt/mgs_mdt")
LUSTRE_OST_DATASET_PREFIX = "ost"
LUSTRE_OST_PARENT_DIRECTORY = "/mnt"

# zfsutils-linux is needed but is not an explicit dependency of the Lustre debs.
LUSTRE_PACKAGES = [
    "lustre-dkms",
    "lustre-server-utils",
    "zfsutils-linux",
    "rdma-core",
]

MGT_MDT_STORAGE = "mgt-mdt"
OST_STORAGE = "ost"

LUSTRE_MODULE_VERSION_PATH = "/sys/module/lustre/version"

# Path is relative to the charm directory. Staged by the `lustrefs-exporter` part.
LUSTREFS_EXPORTER_DEB = Path("debs/prometheus-lustrefs-exporter.deb")
LUSTREFS_EXPORTER_SERVICE = "prometheus-lustrefs-exporter.service"
LUSTREFS_EXPORTER_PORT = 32221
LUSTREFS_EXPORTER_METRICS_PATH = "/metrics"

APT_GET_EXECUTABLE = "/usr/bin/apt-get"
MKFS_LUSTRE_EXECUTABLE = "/usr/sbin/mkfs.lustre"
MOUNT_EXECUTABLE = "/usr/bin/mount"
TRUNCATE_EXECUTABLE = "/usr/bin/truncate"
ZFS_EXECUTABLE = "/usr/sbin/zfs"
ZPOOL_EXECUTABLE = "/usr/sbin/zpool"
