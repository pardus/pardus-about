import itertools
import json
import os
import signal
import stat
import subprocess
import tempfile

# Contents of the mounted partitions are untrusted: limit what is read from them
MAX_OS_RELEASE_SIZE = 64 * 1024
MAX_OS_NAME_LENGTH = 128
MAX_VERSION_ENTRIES = 1024
COMMAND_TIMEOUT = 30

# Filesystems to look for an OS, with the options preventing journal replay:
# "ro" alone may still write to the disk, e.g. of a hibernated OS.
FILESYSTEM_OPTIONS = {
    "ext2": ",errors=remount-ro",
    "ext3": ",noload,errors=remount-ro",
    "ext4": ",noload,errors=remount-ro",
    "xfs": ",norecovery",
    "btrfs": ",rescue=nologreplay",
    "f2fs": ",norecovery",
    "ntfs": "",
    "vfat": "",
    "hfsplus": "",
}


def list_parts():
    ret = []
    for disk in os.listdir("/sys/block"):
        for part in os.listdir(f"/sys/block/{disk}"):
            if not part.startswith(disk):
                continue
            ret.append(part)
    return ret


def get_root_part():
    with open("/proc/mounts", "r") as f:
        for line in f.read().split("\n"):
            if "/" == line.split(" ")[1]:
                return line.split(" ")[0]
    return None


win_table = {
    "10.": "10",
    "6.4": "10",
    "6.3": "8.1",
    "6.2": "8",
    "6.1": "7",
    "6.0": "Vista",
    "5.2": "XP Pro x64",
    "5.1": "XP",
    "5.0": "2000",
    "4.9": "ME",
    "4.1": "98",
    "4.0": "95",
}


def open_beneath(root_fd, path, directory=False):
    """Open a regular file (or directory) under root_fd without following
    symlinks in any path component. Returns None if it is not available."""
    parts = path.split("/")
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    # O_NONBLOCK: do not block if the file is a FIFO
    file_flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC

    fd = os.dup(root_fd)
    try:
        for i, part in enumerate(parts):
            is_dir = directory or i < len(parts) - 1
            if not is_dir:
                # Do not even open special files
                st = os.stat(part, dir_fd=fd, follow_symlinks=False)
                if not stat.S_ISREG(st.st_mode):
                    os.close(fd)
                    return None
            new_fd = os.open(part, dir_flags if is_dir else file_flags, dir_fd=fd)
            os.close(fd)
            fd = new_fd
    except OSError:
        os.close(fd)
        return None
    return fd


def file_exists(root_fd, path):
    fd = open_beneath(root_fd, path)
    if fd is None:
        return False
    os.close(fd)
    return True


def get_windows_version(root_fd):
    fd = open_beneath(root_fd, "Windows/servicing/Version", directory=True)
    if fd is None:
        return ""
    try:
        with os.scandir(fd) as entries:
            for entry in itertools.islice(entries, MAX_VERSION_ENTRIES):
                version = win_table.get(entry.name[:3])
                if version:
                    return version
    finally:
        os.close(fd)
    return ""


def get_linux_name(root_fd):
    # /etc/os-release is usually a symlink to /usr/lib/os-release. Symlinks are
    # not followed, so look at the target directly.
    for path in ("etc/os-release", "usr/lib/os-release"):
        fd = open_beneath(root_fd, path)
        if fd is None:
            continue
        with open(fd, "rb") as f:
            content = f.read(MAX_OS_RELEASE_SIZE).decode("utf-8", errors="replace")
        for line in content.split("\n"):
            if line.startswith("NAME="):
                return line[5:].strip().strip("\"'")[:MAX_OS_NAME_LENGTH]
    return None


def detect_os(root_path):
    name = None
    root_fd = os.open(root_path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        # Windows
        if file_exists(root_fd, "Windows/System32/ntoskrnl.exe"):
            name = "Windows " + get_windows_version(root_fd)
        # Mac OS X
        if file_exists(root_fd, "System/Library/CoreServices/SystemVersion.plist"):
            name = "Mac OS X"
        # Linux
        name = get_linux_name(root_fd) or name
    finally:
        os.close(root_fd)
    return name


def get_filesystem_type(device):
    try:
        p = subprocess.run(
            ["blkid", "-p", "-o", "value", "-s", "TYPE", device],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return ""
    return p.stdout.strip()


def mount_readonly(device, mount_dir):
    fs_type = get_filesystem_type(device)
    if fs_type not in FILESYSTEM_OPTIONS:
        return False

    options = "ro,nosuid,nodev,noexec" + FILESYSTEM_OPTIONS[fs_type]
    p = subprocess.Popen(
        ["mount", "-t", fs_type, "-o", options, device, mount_dir],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        return p.wait(timeout=COMMAND_TIMEOUT) == 0
    except subprocess.TimeoutExpired:
        # Kill the mount helpers (ntfs-3g etc.) too
        os.killpg(p.pid, signal.SIGKILL)
        return False


def get_dualboot_oses():
    dualboot = {}
    root_part = get_root_part()
    for part in list_parts():
        if f"/dev/{part}" == root_part:
            continue
        # Private directory (0700) for each partition, so concurrent runs or a
        # late mount can not mix up the results
        mount_dir = tempfile.mkdtemp(prefix="pardus-about-", dir="/run")
        try:
            if mount_readonly(f"/dev/{part}", mount_dir):
                name = detect_os(mount_dir)
                if name:
                    dualboot[part] = name
        except OSError:
            # Broken filesystem, continue with the other partitions
            pass
        finally:
            subprocess.run(["umount", "-lf", mount_dir], capture_output=True)
            try:
                os.rmdir(mount_dir)
            except OSError:
                pass
    return json.dumps(dualboot)


if __name__ == "__main__":
    print(get_dualboot_oses())
