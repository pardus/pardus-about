"""Command line entry point: run the module without the UI (#12).

From the src/ directory:

    python3 -m util.boothealth                  # no root needed
    python3 -m util.boothealth --esp            # also the EFI partition
                                                # (asks for a password)
    python3 -m util.boothealth --root DIR --esp-json FILE
                                                # a fake root (tests, #8)

Prints {"state": ..., "result": ..., "esp_error": ...} as JSON.
"""

import argparse
import json
import sys

from . import check


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="python3 -m util.boothealth",
        description="Boot Health: check the boot chain and print JSON.")
    parser.add_argument(
        "--root", default="/",
        help="read the system from this directory instead of /")
    parser.add_argument(
        "--kernel-release",
        help="running kernel version (default: uname -r)")
    esp = parser.add_mutually_exclusive_group()
    esp.add_argument(
        "--esp", action="store_true",
        help="read the EFI partition through pkexec (asks for a password)")
    esp.add_argument(
        "--esp-json", metavar="FILE",
        help="take the EFI partition from a saved helper output")
    args = parser.parse_args(argv)
    if args.esp and args.root != "/":
        # pkexec always reads the real /boot/efi; mixing it with a fake
        # root would describe no real system.
        parser.error("--esp reads the real system; with --root use "
                     "--esp-json")
    return args


def main(argv=None, read_esp=check.read_esp):
    args = parse_args(argv)
    state = check.collect_state(args.root, args.kernel_release)
    esp_error = None
    if args.esp:
        esp, esp_error = read_esp()
        state = check.add_esp(state, esp)
    elif args.esp_json:
        with open(args.esp_json, encoding="utf-8") as f:
            state = check.add_esp(state, json.load(f))
    print(json.dumps({
        "state": state,
        "result": check.evaluate(state),
        "esp_error": esp_error,
    }, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
