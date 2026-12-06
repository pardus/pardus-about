"""Tests for report.py: boot_health.json in the system report (#13)."""

import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from util.boothealth import report  # noqa: E402

ESP = {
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


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # An empty directory as root: no /sys/firmware/efi, a Legacy boot.
        self.root = os.path.join(self.tmp.name, "root")
        os.mkdir(self.root)
        self.path = os.path.join(self.tmp.name, "boot_health.json")

    def read(self):
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def test_same_shape_as_the_command_line(self):
        report.write(self.path, lambda: ESP, self.root)
        data = self.read()
        self.assertEqual(set(data), {"state", "result", "esp_error"})
        self.assertEqual(data["state"]["esp"], ESP)
        self.assertIsNone(data["esp_error"])
        self.assertEqual([f["id"] for f in data["result"]["findings"]],
                         ["legacy_boot"])

    def test_helper_error_leaves_esp_null(self):
        def broken():
            raise ImportError("no helper")
        data = report.write(self.path, broken, self.root)
        self.assertIsNone(data["state"]["esp"])
        self.assertEqual(data["esp_error"], "failed")
        self.assertEqual(self.read(), data)

    def test_module_error_is_written_not_raised(self):
        data = report.write(self.path, lambda: ESP,
                            os.path.join(self.tmp.name, "missing\0root"))
        self.assertIn("error", data)
        self.assertEqual(self.read(), data)


if __name__ == "__main__":
    unittest.main()
