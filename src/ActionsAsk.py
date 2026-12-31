#!/usr/bin/python3 -sB

import sys
import os
import subprocess

# pkexec keeps the umask of the calling user. Never create files writable by
# others as root. Bytecode is not written either (-B), see the shebang.
if __name__ == "__main__":
    os.umask(0o022)

from util import SystemReportManager


def run(cmd, capture_output=False):
    return subprocess.run(
        ["pkexec", os.path.abspath(__file__), cmd],
        capture_output=capture_output,
    )


if __name__ == "__main__":
    if len(sys.argv) >= 2:
        cmd = sys.argv[1]

        if cmd == "report":
            SystemReportManager.generate_report()
