"""Build the boot health state object from everything readable without root.

Fills every field of the state object in docs/mimari.md except "esp",
which comes from the privileged helper (BootHealthHelper.py) and is
merged in by the caller. Standard library only; no subprocess, nothing
is written.

This is where raw readings get their meaning. The rule throughout:
write true or false only when the reading settles the question, null
otherwise. rules.py turns a null into "this check could not be done",
never into a warning.

Public API:
    collect(root="/", kernel_release=None) -> state object (dict)
"""

import os
import platform

from . import efivars, pe

SCHEMA_VERSION = 1

EFI_DIR = os.path.join("sys", "firmware", "efi")
CMDLINE = os.path.join("proc", "cmdline")
DPKG_STATUS = os.path.join("var", "lib", "dpkg", "status")
BOOT_DIR = "boot"
LIVE_KERNEL_DIR = os.path.join("run", "live", "medium", "live")

# Kernel status when we cannot tell which kernel is running. Not one of
# pe's four file statuses: no file was looked at, so "missing" (the file
# we expected is not there) would be a different, wrong claim.
STATUS_UNKNOWN = "unknown"

# Debian package names; Pardus 25.2 is expected to use the same ones
# (to be confirmed on an installed system, #7).
PACKAGES = ("shim-signed", "grub-efi-amd64-signed")

# dpkg's status file is a few megabytes at most.
MAX_DPKG_STATUS_SIZE = 64 * 1024 * 1024


def _join(root, relative):
    return os.path.join(root, relative)


def _system_path(relative):
    """The path as the user would see it on the running system."""
    return "/" + relative.replace(os.sep, "/")


def _flag(reading, when_missing):
    """Turn an efivars flag reading into true, false or null."""
    if reading["status"] == efivars.STATUS_OK:
        return reading["value"]
    if reading["status"] == efivars.STATUS_MISSING:
        return when_missing
    return None


def is_live_session(root="/"):
    """True on a Debian live system (boot=live), null if unknown."""
    try:
        with open(_join(root, CMDLINE), "r", encoding="ascii",
                  errors="replace") as f:
            cmdline = f.read(64 * 1024)
    except OSError:
        return None
    return "boot=live" in cmdline.split()


def efivars_mounted(root="/"):
    """True if efivarfs looks mounted at /sys/firmware/efi/efivars.

    The kernel creates the directory itself, so it exists (empty) even
    when efivarfs is not mounted; existence proves nothing. We accept a
    mount point, or a directory holding at least one variable: a mounted
    efivarfs is never empty, the firmware always keeps BootOrder and
    friends there. Both checks can be tested with a fake root.
    """
    path = _join(root, efivars.EFIVARS_DIR)
    if os.path.ismount(path):
        return True
    try:
        return len(os.listdir(path)) > 0
    except OSError:
        return False


def collect_firmware(root, variables):
    # The kernel creates /sys/firmware/efi only when booted through UEFI.
    # Without UEFI there is no Secure Boot: "off" is a fact, not unknown.
    uefi = os.path.isdir(_join(root, EFI_DIR))
    # SecureBoot and SetupMode are standard since UEFI 2.3.1. If they
    # are absent from a mounted efivarfs the firmware has no Secure Boot,
    # so it is off. On UEFI without efivarfs we read nothing, so we know
    # nothing.
    when_missing = False if (not uefi or efivars_mounted(root)) else None
    return {
        "uefi": uefi,
        "secure_boot": _flag(variables["SecureBoot"], when_missing),
        "setup_mode": _flag(variables["SetupMode"], when_missing),
    }


def collect_shim(variables):
    mok_list = variables["MokListRT"]
    sbat_level = variables["SbatLevelRT"]

    # shim always creates MokListRT when it boots the system. Without
    # shim in the chain a missing MokSBStateRT tells us nothing.
    shim_booted = mok_list["status"] == efivars.STATUS_OK
    return {
        "validation_disabled": _flag(
            variables["MokSBStateRT"], False if shim_booted else None
        ),
        "mok_hashes": mok_list["sha256"] if shim_booted else None,
        # Missing here means a shim older than SBAT: we cannot compare.
        "sbat_level": sbat_level["components"]
        if sbat_level["status"] == efivars.STATUS_OK else None,
    }


def _live_kernel(root, kernel_release):
    """(relative path or None, status if no path) on a live medium.

    Preference: the file named for the running release, then the plain
    "vmlinuz" Debian live uses, then the only vmlinuz* file if there is
    exactly one. No candidate at all: "missing". Several candidates and
    none matches: we cannot tell which one is running, so "unknown".
    """
    directory = _join(root, LIVE_KERNEL_DIR)
    try:
        names = os.listdir(directory)
    except OSError:
        return None, pe.STATUS_MISSING
    for name in ("vmlinuz-" + kernel_release, "vmlinuz"):
        if name in names:
            return os.path.join(LIVE_KERNEL_DIR, name), None
    candidates = [name for name in names if name.startswith("vmlinuz")]
    if len(candidates) == 1:
        return os.path.join(LIVE_KERNEL_DIR, candidates[0]), None
    if candidates:
        return None, STATUS_UNKNOWN
    return None, pe.STATUS_MISSING


def _kernel_not_read(status, path):
    return {"path": path, "status": status, "pe": None}


def collect_kernel(root, kernel_release, live_session):
    """Signature status of the kernel the system is running."""
    if live_session is None:
        # /proc/cmdline unreadable: we do not know whether the running
        # kernel came from /boot or from a live medium, so read neither.
        return _kernel_not_read(STATUS_UNKNOWN, None)
    if live_session:
        relative, status = _live_kernel(root, kernel_release)
        if relative is None:
            # No fallback to /boot: that file is not what GRUB loaded in
            # a live session, so reading it would judge the wrong kernel.
            return _kernel_not_read(
                status,
                _system_path(os.path.join(LIVE_KERNEL_DIR, "vmlinuz"))
                if status == pe.STATUS_MISSING else None,
            )
    else:
        relative = os.path.join(BOOT_DIR, "vmlinuz-" + kernel_release)

    result = pe.inspect_file(_join(root, relative))
    return {
        "path": _system_path(relative),
        "status": result["status"],
        "pe": result["pe"],
    }


def parse_dpkg_status(text, wanted):
    """Return {package: installed?} for each wanted package."""
    installed = {name: False for name in wanted}
    for stanza in text.split("\n\n"):
        package = status = None
        for line in stanza.splitlines():
            if line.startswith("Package:"):
                package = line.split(":", 1)[1].strip()
            elif line.startswith("Status:"):
                status = line.split(":", 1)[1].split()
        # "install ok installed": the last word is the current state.
        if package in installed and status and status[-1] == "installed":
            installed[package] = True
    return installed


def collect_packages(root):
    try:
        with open(_join(root, DPKG_STATUS), "r", encoding="utf-8",
                  errors="replace") as f:
            text = f.read(MAX_DPKG_STATUS_SIZE + 1)
    except OSError:
        return {name: None for name in PACKAGES}
    if len(text) > MAX_DPKG_STATUS_SIZE:
        return {name: None for name in PACKAGES}
    return parse_dpkg_status(text, PACKAGES)


def collect(root="/", kernel_release=None):
    """The state object, with "esp" left as None for the helper to fill."""
    if kernel_release is None:
        kernel_release = platform.release()

    variables = efivars.read_all(root)
    live_session = is_live_session(root)
    return {
        "schema": SCHEMA_VERSION,
        "live_session": live_session,
        "firmware": collect_firmware(root, variables),
        "shim": collect_shim(variables),
        "kernel": collect_kernel(root, kernel_release, live_session),
        "packages": collect_packages(root),
        "esp": None,
    }
