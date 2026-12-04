"""Tests for check.py and the command line entry point (#12).

pkexec is never started: read_esp() takes the function that would run
it, and these tests pass a fake one.
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from util.boothealth import check  # noqa: E402
from util.boothealth import __main__ as cli  # noqa: E402

# What the helper printed on the Pardus 25.2 VM (docs/pardus-dogrulama.md),
# shortened to the fields the rules read.
VM_ESP = {
    "path": "/boot/efi",
    "files": [
        {"role": "shim", "path": "/boot/efi/EFI/pardus/shimx64.efi",
         "status": "missing", "pe": None},
        {"role": "grub", "path": "/boot/efi/EFI/pardus/grubx64.efi",
         "status": "ok",
         "pe": {"signed": False, "signature_count": 0, "sbat": None}},
        {"role": "fallback", "path": "/boot/efi/EFI/BOOT/BOOTX64.EFI",
         "status": "ok",
         "pe": {"signed": False, "signature_count": 0, "sbat": None}},
    ],
    "errors": [],
}

VM_STATE = {
    "schema": 1,
    "live_session": False,
    "firmware": {"uefi": True, "secure_boot": False, "setup_mode": False},
    "shim": {"validation_disabled": None, "mok_hashes": None,
             "sbat_level": None},
    "kernel": {"path": "/boot/vmlinuz-6.12.118+deb13-amd64", "status": "ok",
               "pe": {"signed": True, "signature_count": 1, "sbat": None}},
    "packages": {"shim-signed": True, "grub-efi-amd64-signed": False},
    "esp": None,
}


def fake_run(returncode, stdout=b"", calls=None):
    def run(command, **kwargs):
        if calls is not None:
            calls.append((command, kwargs))
        return subprocess.CompletedProcess(command, returncode, stdout, b"")
    return run


def ids(result):
    return [finding["id"] for finding in result["findings"]]


class ReadEspTests(unittest.TestCase):
    def test_success(self):
        out = json.dumps(VM_ESP).encode()
        self.assertEqual(check.read_esp(run=fake_run(0, out)), (VM_ESP, None))

    def test_runs_pkexec_with_the_helper_and_nothing_else(self):
        calls = []
        check.read_esp(run=fake_run(0, b"{}", calls), helper="/x/helper")
        command, kwargs = calls[0]
        self.assertEqual(command, ["pkexec", "/x/helper"])
        self.assertIs(kwargs["check"], False)

    def test_dismissed_dialog_is_cancelled(self):
        self.assertEqual(check.read_esp(run=fake_run(126)),
                         (None, check.REASON_CANCELLED))

    def test_not_authorized_is_denied(self):
        self.assertEqual(check.read_esp(run=fake_run(127)),
                         (None, check.REASON_DENIED))

    def test_other_exit_codes_fail(self):
        for code in (1, 2, 255):
            with self.subTest(code=code):
                self.assertEqual(check.read_esp(run=fake_run(code)),
                                 (None, check.REASON_FAILED))

    def test_bad_output_fails(self):
        for out in (b"", b"not json", b"\xff\xfe", b"[]", b'{"path": "/"}',
                    b'{"files": "x"}'):
            with self.subTest(out=out):
                self.assertEqual(check.read_esp(run=fake_run(0, out)),
                                 (None, check.REASON_FAILED))

    def test_missing_pkexec_fails(self):
        def run(command, **kwargs):
            raise FileNotFoundError(command[0])
        self.assertEqual(check.read_esp(run=run),
                         (None, check.REASON_FAILED))


class StepTests(unittest.TestCase):
    def test_add_esp_does_not_change_the_state(self):
        state = dict(VM_STATE)
        combined = check.add_esp(state, VM_ESP)
        self.assertIsNone(state["esp"])
        self.assertIs(combined["esp"], VM_ESP)

    def test_steps_on_the_pardus_vm_data(self):
        # Without the partition: only esp_not_checked.
        self.assertEqual(ids(check.evaluate(VM_STATE)), ["esp_not_checked"])
        # With it: what the module printed on the VM after rule 18.
        result = check.evaluate(check.add_esp(VM_STATE, VM_ESP))
        self.assertEqual(result["overall"], "warning")
        self.assertEqual(ids(result),
                         ["sb_off_grub_unsigned", "sb_off_no_shim"])

    def test_cancelled_prompt_keeps_esp_not_checked(self):
        esp, reason = check.read_esp(run=fake_run(126))
        result = check.evaluate(check.add_esp(VM_STATE, esp))
        self.assertEqual(reason, check.REASON_CANCELLED)
        self.assertEqual(ids(result), ["esp_not_checked"])

    def test_dev_helper_path(self):
        self.assertTrue(check.DEV_HELPER.endswith(
            os.path.join("src", "BootHealthHelper.py")))


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.root))
        # A UEFI machine with efivarfs mounted and Secure Boot off.
        efivars = os.path.join(self.root, "sys", "firmware", "efi",
                               "efivars")
        os.makedirs(efivars)
        name = "SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
        with open(os.path.join(efivars, name), "wb") as f:
            f.write(b"\x06\x00\x00\x00\x00")
        os.makedirs(os.path.join(self.root, "proc"))
        with open(os.path.join(self.root, "proc", "cmdline"), "w") as f:
            f.write("quiet")

    def run_cli(self, argv, **kwargs):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(argv, **kwargs)
        return code, json.loads(out.getvalue())

    def test_root_without_esp(self):
        code, out = self.run_cli(["--root", self.root,
                                  "--kernel-release", "6.12.0"])
        self.assertEqual(code, 0)
        self.assertIs(out["state"]["firmware"]["secure_boot"], False)
        self.assertIsNone(out["state"]["esp"])
        self.assertIn("esp_not_checked", ids(out["result"]))
        self.assertIsNone(out["esp_error"])

    def test_esp_json(self):
        path = os.path.join(self.root, "esp.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(VM_ESP, f)
        _, out = self.run_cli(["--root", self.root, "--kernel-release",
                               "6.12.0", "--esp-json", path])
        self.assertEqual(out["state"]["esp"], VM_ESP)
        self.assertIn("sb_off_grub_unsigned", ids(out["result"]))
        self.assertNotIn("esp_not_checked", ids(out["result"]))

    def test_esp_reports_why_it_failed(self):
        _, out = self.run_cli(
            ["--esp"], read_esp=lambda: (None, check.REASON_DENIED))
        self.assertEqual(out["esp_error"], check.REASON_DENIED)
        self.assertIsNone(out["state"]["esp"])

    def test_esp_with_fake_root_is_refused(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                cli.parse_args(["--root", self.root, "--esp"])

    def test_esp_and_esp_json_are_exclusive(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                cli.parse_args(["--esp", "--esp-json", "x"])


if __name__ == "__main__":
    unittest.main()
