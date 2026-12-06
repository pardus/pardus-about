import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from util import ComputerManager
from util.boothealth import report as boot_health_report

# Set per run: a private directory created by tempfile.mkdtemp() in generate_report()
ARCHIVE_DIR = None


def detect_pkexec_user():
    uid = "0"
    if "PKEXEC_UID" in os.environ:
        uid = os.environ["PKEXEC_UID"]
    with open("/etc/passwd", "r") as f:
        for line in f.read().strip().split("\n"):
            if uid == line.split(":")[2]:
                return line.split(":")[0]
    return "root"


pkexec_user = detect_pkexec_user()


def run_and_save(command, command_name=None):
    """Usage: run_and_save(["journalctl", "-q", "-n", 1000]), it will be saved in {ARCHIVE_DIR}/{pkexec_user}/journalctl"""

    if not command:
        return

    if command_name is None:
        command_name = "_".join(command)
        command_name = command_name.replace("_/", "")

    try:
        target_file = f"{ARCHIVE_DIR}/{pkexec_user}/{command_name}"
        if os.path.exists(target_file):
            os.unlink(target_file)
        with open(target_file, "w") as f:
            subprocess.run(command, stdout=f, stderr=f)
    except:
        # ignore fails
        pass


def copy(path):
    new_path = Path(f"{ARCHIVE_DIR}/{pkexec_user}/{path}")

    if os.path.isfile(path):
        # Create parents
        new_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, new_path, follow_symlinks=False)
    elif os.path.isdir(path):
        new_path.mkdir(parents=True, exist_ok=True)
        shutil.copytree(path, new_path, symlinks=False, dirs_exist_ok=True)
    else:
        print("Not a file, nor a directory:", path, file=sys.stderr)


def generate_report():
    global ARCHIVE_DIR

    # Unique directory, mode 0700, owned by root. Other local users can not
    # pre-create it or place symlinks in it (no TOCTOU / symlink attack).
    ARCHIVE_DIR = tempfile.mkdtemp(prefix="pardus_system_report_", dir="/tmp")
    try:
        _generate_report()
    except BaseException:
        shutil.rmtree(ARCHIVE_DIR, ignore_errors=True)
        raise

    # Caller reads the directory path from stdout
    print(ARCHIVE_DIR)


def _generate_report():
    # Make dir
    os.makedirs(f"{ARCHIVE_DIR}/{pkexec_user}")

    # Program outputs
    run_and_save(
        ["env", "-i", "/bin/bash", "-c", "source /etc/profile ; env"],
        command_name="env_root",
    )
    run_and_save(["dmesg"])
    run_and_save(
        ["journalctl", "-q", "--since", "7 day ago"], command_name="journal_system"
    )
    run_and_save(["timedatectl"])
    run_and_save(["lsblk", "-J", "-f"])
    run_and_save(["df", "-al", "-x", "autofs"])
    run_and_save(["dmidecode"])
    run_and_save(["free"])
    run_and_save(["hostname"])
    run_and_save(["dpkg", "-l"])
    run_and_save(["ip", "-o", "addr"])
    run_and_save(["ip", "route", "show", "table", "all"])
    run_and_save(["lsb_release", "-a"])
    run_and_save(["lsusb"])
    run_and_save(["top", "-b", "-n", "1"])
    run_and_save(["lsmod"])
    run_and_save(["blkid"])
    run_and_save(["fdisk", "-l", "-x"])
    run_and_save(["lspci", "-nnvv"])
    run_and_save(["mount", "-l"])
    run_and_save(["nmcli", "dev", "show"])
    run_and_save(["nmcli", "con", "show"])
    run_and_save(["netstat", "-W", "-neopa"])
    run_and_save(["ps", "auxwwwm"])
    run_and_save(["pstree", "-lp"])
    run_and_save(["find", "/", "-maxdepth", "2", "-type", "l", "-ls"])
    run_and_save(["uname", "-a"])
    run_and_save(["apt", "list"])
    run_and_save(["sysctl", "--all"])
    run_and_save(["docker", "ps", "-a"])
    run_and_save(["uptime"])

    # Copy Logs
    copy("/var/log/apt")
    copy("/var/log/auth.log")
    copy("/var/log/boot.log")
    copy("/var/log/daemon.log")
    copy("/var/log/dpkg.log")
    copy("/var/log/kern.log")
    copy("/var/log/syslog")
    copy("/var/log/user.log")
    copy("/var/log/pardus-installer.log")

    # Copy configs
    copy("/etc/hosts")
    copy("/boot/grub/grub.cfg")
    copy("/boot/config-{}".format(os.uname().release))
    copy("/etc/resolv.conf")
    copy("/etc/environment")
    copy("/etc/apt/sources.list")
    copy("/etc/apt/sources.list.d")

    # Boot Health summary (#13). We are root here, so the EFI partition is
    # read directly, without asking for a second password.
    save_boot_health()

    # Give the report to the requesting user. ARCHIVE_DIR stays 0700,
    # so other users can not read the logs.
    subprocess.run(["chown", "-R", "-P", pkexec_user, ARCHIVE_DIR], check=True)


def save_boot_health():
    def read_esp():
        # src/BootHealthHelper.py; src/ is on sys.path (ActionsAsk.py).
        import BootHealthHelper

        return BootHealthHelper.collect_esp(BootHealthHelper.ESP_PATH)

    try:
        boot_health_report.write(
            f"{ARCHIVE_DIR}/{pkexec_user}/boot_health.json", read_esp
        )
    except OSError:
        # ignore fails, like the other files of the report
        pass


def generate_user_report():
    # General System Hardware Report
    hardware_info = json.dumps(
        ComputerManager.ComputerManager().get_all_device_info(), indent=2
    )

    with open(f"{ARCHIVE_DIR}/{pkexec_user}/system_info.json", "w") as f:
        f.write(hardware_info)

    # Program outputs
    run_and_save(["env"], command_name="env_user")
    run_and_save(["dconf", "dump", "/"])
    run_and_save(
        ["journalctl", "--user", "-q", "--since", "7 day ago"],
        command_name="journal_user",
    )
    run_and_save(["flatpak", "list"])


def archive_and_copy_to_desktop(desktop_path, archive_name):
    return subprocess.run(
        [
            "tar",
            "-czf",
            f"{desktop_path}/{archive_name}",
            "--ignore-failed-read",
            f"--directory={ARCHIVE_DIR}",
            ".",
        ]
    )


def remove_archive_dir():
    if ARCHIVE_DIR and os.path.isdir(ARCHIVE_DIR) and not os.path.islink(ARCHIVE_DIR):
        shutil.rmtree(ARCHIVE_DIR, ignore_errors=True)
