"""Tests for messages.py (#9).

The texts themselves are reviewed by people; these tests make sure no
finding is left without a text, the wording follows the evidence field
(docs/mimari.md, decision 2), and every text has a Turkish translation
in po/tr.po.
"""

import ast
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
sys.path.insert(0, SRC)

from util.boothealth import messages, rules  # noqa: E402

MESSAGES_PY = os.path.join(SRC, "util", "boothealth", "messages.py")
PAGE_PY = os.path.join(SRC, "widget", "BootHealthPage.py")
RULES_PY = os.path.join(SRC, "util", "boothealth", "rules.py")
TR_PO = os.path.join(HERE, "..", "po", "tr.po")

# docs/mimari.md, the subject list after the combination rules.
SUBJECTS = ("SecureBoot", "SetupMode", "MokSBStateRT", "MokListRT",
            "SbatLevelRT", "kernel", "grub", "shim", "grub_sbat")


def marked_strings(path):
    """String literals passed to _() or N_() in a source file."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    found = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in ("_", "N_")
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            found.append(node.args[0].value)
    return found


def read_po(path):
    """msgid -> msgstr for the active (not obsolete) entries of a .po."""
    def unquote(line):
        return ast.literal_eval(line)

    entries = {}
    msgid = msgstr = None
    target = None
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines() + [""]
    for line in lines:
        if line.startswith("msgid "):
            msgid, msgstr, target = unquote(line[6:]), None, "id"
        elif line.startswith("msgstr "):
            msgstr, target = unquote(line[7:]), "str"
        elif line.startswith('"') and target == "id":
            msgid += unquote(line)
        elif line.startswith('"') and target == "str":
            msgstr += unquote(line)
        else:
            if msgid is not None and msgstr is not None:
                entries[msgid] = msgstr
            msgid = msgstr = target = None
    return entries


class FindingTextTests(unittest.TestCase):
    def check_complete(self, message):
        for key in ("title", "detail", "action"):
            self.assertTrue(message[key], key)
        self.assertNotIn("%s", message["action"])

    def test_every_finding_id_has_a_text(self):
        self.assertEqual(set(messages.FINDINGS), set(rules.FINDINGS))
        for finding_id in rules.FINDINGS:
            with self.subTest(finding_id):
                self.check_complete(
                    messages.finding_message({"id": finding_id}))

    def test_every_subject_has_its_own_text(self):
        titles = set()
        for subject in SUBJECTS:
            with self.subTest(subject):
                message = messages.finding_message(
                    {"id": "check_unavailable", "subject": subject})
                self.check_complete(message)
                titles.add(message["title"])
        self.assertEqual(len(titles), len(SUBJECTS))

    def test_subjects_used_by_rules_are_covered(self):
        with open(RULES_PY, encoding="utf-8") as f:
            used = set(re.findall(r'unavailable\("(\w+)"\)', f.read()))
        # kernel, grub and shim are reported through _report_unknown().
        used |= {"kernel", "grub", "shim"}
        self.assertEqual(used - set(messages.SUBJECTS), set())
        self.assertEqual(set(SUBJECTS), set(messages.SUBJECTS))

    def test_unknown_id_or_subject_does_not_raise(self):
        self.check_complete(messages.finding_message({"id": "new_rule"}))
        self.check_complete(messages.finding_message(
            {"id": "check_unavailable", "subject": "Something"}))

    def test_variants_of_shim_validation_disabled(self):
        signed = messages.finding_message(
            {"id": "shim_validation_disabled", "variant": "chain_signed"})
        unsigned = messages.finding_message(
            {"id": "shim_validation_disabled",
             "variant": "chain_unsigned"})
        unknown = messages.finding_message(
            {"id": "shim_validation_disabled", "variant": None})
        self.assertIn("--enable-validation", signed["action"])
        self.assertIn("--disable-validation", signed["undo"])
        # Combination rule 5: not knowing shows the cautious advice.
        self.assertEqual(unknown["action"], unsigned["action"])
        self.assertNotIn("enable", unknown["action"])
        self.assertIsNone(unknown["undo"])

    def test_esp_not_checked_names_the_button(self):
        message = messages.finding_message({"id": "esp_not_checked"})
        self.assertIn(messages.BUTTON_INSPECT_ESP, message["action"])

    def test_live_note_only_in_live_session(self):
        finding = {"id": "sb_off_grub_unsigned"}
        self.assertIsNone(messages.finding_message(finding)["live_note"])
        self.assertTrue(
            messages.finding_message(finding, True)["live_note"])

    def test_one_step_with_undo_where_the_table_has_one(self):
        # docs/mimari.md: these findings come with a way back.
        for finding_id in ("sb_off_chain_signed", "sb_off_no_shim",
                           "sb_off_shim_unsigned", "sb_off_grub_unsigned",
                           "sb_off_kernel_unsigned", "sb_on_grub_mok_hash",
                           "sb_on_grub_changed", "sb_on_kernel_unsigned",
                           "setup_mode", "grub_sbat_revoked"):
            with self.subTest(finding_id):
                self.assertTrue(messages.finding_message(
                    {"id": finding_id})["undo"])

    def test_found_signature_is_not_called_valid(self):
        # Decision 2: signature_present allows "found", never "valid".
        for finding_id, (_, evidence) in rules.FINDINGS.items():
            if evidence != rules.EVIDENCE_PRESENT:
                continue
            message = messages.finding_message({"id": finding_id})
            text = " ".join(v for v in message.values() if v).lower()
            self.assertIn("not verified", text)
            self.assertNotIn("valid", text.replace("not verified", ""))

    def test_overall_and_esp_texts(self):
        for level in ("ok", "info", "warning"):
            self.assertTrue(messages.overall_title(level))
        for reason in ("cancelled", "denied", "failed", "other"):
            self.assertTrue(messages.esp_reason_text(reason))
        self.assertIn("/boot/efi",
                      messages.esp_error_text("esp_not_mounted"))


class TranslationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.po = read_po(TR_PO)

    def test_every_text_is_translated(self):
        for path in (MESSAGES_PY, PAGE_PY):
            for text in marked_strings(path):
                with self.subTest(text=text):
                    self.assertIn(text, self.po)
                    self.assertTrue(self.po[text])

    def test_format_markers_are_kept(self):
        for msgid, msgstr in self.po.items():
            if msgstr and "%s" in msgid:
                with self.subTest(msgid):
                    self.assertEqual(msgid.count("%s"), msgstr.count("%s"))

    def test_button_label_matches_in_turkish(self):
        button = self.po[messages.BUTTON_INSPECT_ESP]
        action = self.po["For the full result, press “%s”."]
        self.assertIn(button, action % button)

    def test_page_title_is_translated(self):
        self.assertEqual(self.po["Boot Health"],
                         "Önyükleme Sağlığı")


if __name__ == "__main__":
    unittest.main()
