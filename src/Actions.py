#!/usr/bin/python3 -sB

import sys
import os
import subprocess

# pkexec keeps the umask of the calling user. Never create files writable by
# others as root. Bytecode is not written either (-B), see the shebang.
if __name__ == "__main__":
    os.umask(0o022)

from util import ACPIManager
from util import DualBootManager


def run(cmd, capture_output=False):
    return subprocess.run(
        ["pkexec", os.path.abspath(__file__), cmd],
        capture_output=capture_output,
    )


if __name__ == "__main__":
    if len(sys.argv) >= 2:
        cmd = sys.argv[1]

        if cmd == "acpi":
            if ACPIManager.is_acpi_supported():
                sys.exit(0)
            else:
                sys.exit(1)
        elif cmd == "dualboot":
            print(DualBootManager.get_dualboot_oses())
