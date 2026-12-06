"""Finding ids -> translatable messages (#9).

rules.py returns ids, levels and evidence, never text. This module turns
a finding into the text the Boot Health page shows. The texts are in
English, marked with _() for xgettext, and translated at call time with
the application's gettext domain (po/tr.po), as in the rest of
pardus-about. The marker is called _() because update-translations.sh
runs xgettext with its default keywords; translate() translates the
text when it is shown.

Every finding has four parts (docs/mimari.md, "Bulgu kimlikleri" and
decision 5):

    title   what was found, in one line
    detail  why it matters
    action  the one recommended step
    undo    how to take the step back, or None

The wording follows the evidence field: a signature that was only found
is "found", never "valid" (decision 2).

Public API:
    finding_message(finding, live_session=False) -> dict
    overall_title(level) -> str
    esp_reason_text(reason) -> str
    esp_error_text(error) -> str
"""

import locale


def _(text):
    """Mark text for xgettext; translate() translates it when shown."""
    return text


def translate(text):
    """Translate with the domain set by the application (pardus-about)."""
    if not text:
        return text
    return locale.gettext(text)


# The label of the button on the page; esp_not_checked refers to it.
BUTTON_INSPECT_ESP = _("Also inspect the EFI partition")

UNDO_BIOS_SB_OFF = _(
    "If Pardus does not start, turn off Secure Boot in the BIOS.")
UNDO_TURNED_ON = _(
    "If you turned it on, turn it off again in the BIOS.")
ACTION_DO_NOT_TURN_ON = _("Do not turn on Secure Boot.")
ACTION_NEXT_BOOT = _(
    "The next start may fail; be aware of this before restarting.")
ACTION_NONE = _("No action needed.")

FINDINGS = {
    "legacy_boot": {
        "title": _("The computer was started in Legacy (BIOS) mode"),
        "detail": _(
            "Secure Boot is only available when the computer starts in "
            "UEFI mode."),
        "action": _(
            "No action needed; Secure Boot cannot be used in this mode."),
        "undo": None,
    },
    "sb_off_chain_signed": {
        "title": _(
            "Secure Boot is off; signatures were found on the boot files"),
        "detail": _(
            "shim, GRUB and the kernel each carry a signature. The "
            "signatures were not verified, so it cannot be guaranteed "
            "that the system will start with Secure Boot on."),
        "action": _(
            "If you want to turn on Secure Boot, do it knowing the undo "
            "step below."),
        "undo": UNDO_BIOS_SB_OFF,
    },
    "sb_off_no_shim": {
        "title": _("Secure Boot is off; there is no shim on the EFI "
                   "partition"),
        "detail": _(
            "EFI/pardus/shimx64.efi was not found. shim is the signed "
            "first stage through which Linux systems normally start with "
            "Secure Boot. Only this expected location was checked."),
        "action": ACTION_DO_NOT_TURN_ON,
        "undo": UNDO_TURNED_ON,
    },
    "sb_off_shim_unsigned": {
        "title": _("Secure Boot is off; shim has no signature"),
        "detail": _(
            "No signature was found on shim. With Secure Boot on, the "
            "firmware would reject it and Pardus would not start."),
        "action": ACTION_DO_NOT_TURN_ON,
        "undo": UNDO_TURNED_ON,
    },
    "sb_off_grub_unsigned": {
        "title": _("Secure Boot is off; GRUB has no signature"),
        "detail": _(
            "No signature was found on the GRUB boot loader. With Secure "
            "Boot on, it would be rejected and Pardus would not start."),
        "action": ACTION_DO_NOT_TURN_ON,
        "undo": UNDO_TURNED_ON,
    },
    "sb_off_kernel_unsigned": {
        "title": _("Secure Boot is off; the kernel has no signature"),
        "detail": _(
            "No signature was found on the file of the running kernel. "
            "With Secure Boot on, it would be rejected and Pardus would "
            "not start."),
        "action": ACTION_DO_NOT_TURN_ON,
        "undo": UNDO_TURNED_ON,
    },
    "sb_on_chain_ok": {
        "title": _("Secure Boot is on and the boot chain looks fine"),
        "detail": _(
            "The system was started with Secure Boot, shim validation is "
            "on, and GRUB and the kernel on disk carry signatures."),
        "action": ACTION_NONE,
        "undo": None,
    },
    "sb_on_grub_mok_hash": {
        "title": _("GRUB has no signature but is enrolled in MOK"),
        "detail": _(
            "GRUB starts because its hash is enrolled in the MOK list. A "
            "GRUB update changes the hash, and then Pardus may not "
            "start."),
        "action": _(
            "After a GRUB update, check this page before restarting."),
        "undo": UNDO_BIOS_SB_OFF,
    },
    "sb_on_grub_changed": {
        "title": _("GRUB on disk has changed since the system started"),
        "detail": _(
            "Secure Boot is on, but GRUB on disk has no signature and its "
            "hash is not in the MOK list. It was probably replaced after "
            "the system started, for example by an update."),
        "action": ACTION_NEXT_BOOT,
        "undo": UNDO_BIOS_SB_OFF,
    },
    "sb_on_kernel_unsigned": {
        "title": _("The file of the running kernel has no signature"),
        "detail": _(
            "Secure Boot is on, but no signature was found on the file of "
            "the running kernel. It was probably replaced after the "
            "system started."),
        "action": ACTION_NEXT_BOOT,
        "undo": UNDO_BIOS_SB_OFF,
    },
    "shim_validation_disabled": {
        "title": _("shim validation is turned off"),
        "detail": _(
            "Secure Boot is on, but shim does not check the signatures of "
            "GRUB and the kernel."),
        # action and undo depend on the variant; see VARIANTS.
        "action": None,
        "undo": None,
    },
    "setup_mode": {
        "title": _("Secure Boot keys are not enrolled (Setup Mode)"),
        "detail": _(
            "The firmware is in Setup Mode: without enrolled keys Secure "
            "Boot checks nothing, and any program can enroll its own "
            "keys."),
        "action": _("Restore the factory Secure Boot keys in the BIOS."),
        "undo": _("To go back, delete the keys in the BIOS again."),
    },
    "grub_sbat_revoked": {
        "title": _("This version of GRUB has been revoked (SBAT)"),
        "detail": _(
            "The SBAT generation of GRUB is lower than the minimum shim "
            "accepts on this computer. With Secure Boot on, shim would "
            "reject this GRUB."),
        "action": _(
            "Do not turn on Secure Boot; if it is on, update the system "
            "before restarting."),
        "undo": UNDO_BIOS_SB_OFF,
    },
    "esp_not_checked": {
        "title": _("The EFI partition was not inspected"),
        "detail": _(
            "shim and GRUB are on the EFI partition, which only an "
            "administrator can read. This result was given without "
            "them."),
        # Contains the button label; see finding_message().
        "action": _("For the full result, press “%s”."),
        "undo": None,
    },
    "check_unavailable": {
        # title and detail depend on the subject; see SUBJECTS.
        "title": None,
        "detail": None,
        "action": _(
            "No action needed; the result was given without this check."),
        "undo": None,
    },
}

# shim_validation_disabled: the rule engine picks the advice (combination
# rule 5). None means it could not tell, so the cautious advice is shown.
VARIANTS = {
    "chain_signed": {
        "note": _(
            "Signatures were found on GRUB and the kernel; they were not "
            "verified."),
        "action": _(
            "You can try turning validation back on with "
            "“sudo mokutil --enable-validation”."),
        "undo": _(
            "To go back: “sudo mokutil --disable-validation”. If "
            "Pardus does not start, first turn off Secure Boot in the "
            "BIOS."),
    },
    "chain_unsigned": {
        "note": _(
            "GRUB or the kernel has no signature; with validation on, "
            "Pardus would not start."),
        "action": _("Leave it as it is."),
        "undo": None,
    },
    None: {
        "note": _(
            "The signatures of GRUB and the kernel could not be checked."),
        "action": _("Leave it as it is."),
        "undo": None,
    },
}

# check_unavailable subjects (docs/mimari.md, end of "Bulgu kimlikleri").
SUBJECTS = {
    "SecureBoot": (
        _("The Secure Boot state could not be checked"),
        _("The SecureBoot variable could not be read."),
    ),
    "SetupMode": (
        _("Setup Mode could not be checked"),
        _("The SetupMode variable could not be read."),
    ),
    "MokSBStateRT": (
        _("shim validation could not be checked"),
        _("Whether shim checks signatures could not be read "
          "(MokSBStateRT)."),
    ),
    "MokListRT": (
        _("The MOK list could not be checked"),
        _("The MOK list could not be read, so GRUB could not be "
          "compared with it (MokListRT)."),
    ),
    "SbatLevelRT": (
        _("SBAT revocations could not be checked"),
        _("The SBAT level of this computer could not be read "
          "(SbatLevelRT)."),
    ),
    "kernel": (
        _("The kernel could not be checked"),
        _("The file of the running kernel could not be found or read."),
    ),
    "grub": (
        _("GRUB could not be checked"),
        _("GRUB on the EFI partition could not be read."),
    ),
    "shim": (
        _("shim could not be checked"),
        _("shim on the EFI partition could not be read."),
    ),
    "grub_sbat": (
        _("The SBAT section of GRUB could not be checked"),
        _("GRUB has no SBAT section, or it could not be read."),
    ),
}
UNKNOWN_SUBJECT = (
    _("A check could not be done"),
    _("A value needed for this check could not be read."),
)

LIVE_NOTE = _("This is a live session, not the installed system.")

OVERALL = {
    "ok": _("No problems found"),
    "info": _("See the notes below"),
    "warning": _("Action recommended"),
}

ESP_REASONS = {
    "cancelled": _(
        "The password window was closed, so the EFI partition was not "
        "inspected."),
    "denied": _(
        "Permission was not given, so the EFI partition was not "
        "inspected."),
    "failed": _("The EFI partition could not be inspected."),
}

ESP_ERRORS = {
    "esp_not_mounted": _(
        "The EFI partition is not mounted at /boot/efi, so its files "
        "could not be read."),
}


def finding_message(finding, live_session=False):
    """Translated texts of one finding.

    Returns {"title", "detail", "action", "undo", "live_note"}; undo and
    live_note may be None. Unknown ids get a neutral text instead of an
    error, so a new rule never breaks the page.
    """
    finding_id = finding.get("id")
    entry = FINDINGS.get(finding_id)
    if entry is None:
        title, detail = UNKNOWN_SUBJECT
        texts = {"title": title, "detail": detail,
                 "action": ACTION_NONE, "undo": None}
    else:
        texts = dict(entry)

    if finding_id == "check_unavailable":
        title, detail = SUBJECTS.get(finding.get("subject"),
                                     UNKNOWN_SUBJECT)
        texts["title"], texts["detail"] = title, detail

    message = {key: translate(texts[key])
               for key in ("title", "detail", "action", "undo")}

    if finding_id == "shim_validation_disabled":
        variant = VARIANTS.get(finding.get("variant"), VARIANTS[None])
        message["detail"] = "{} {}".format(
            message["detail"], translate(variant["note"]))
        message["action"] = translate(variant["action"])
        message["undo"] = translate(variant["undo"])
    elif finding_id == "esp_not_checked":
        button = translate(BUTTON_INSPECT_ESP)
        message["action"] = message["action"] % button

    message["live_note"] = translate(LIVE_NOTE) if live_session else None
    return message


def overall_title(level):
    """Heading for the overall level of a result."""
    return translate(OVERALL.get(level, OVERALL["info"]))


def esp_reason_text(reason):
    """Why the EFI partition was not inspected (check.read_esp)."""
    return translate(ESP_REASONS.get(reason, ESP_REASONS["failed"]))


def esp_error_text(error):
    """Text for an entry of esp["errors"] (the helper)."""
    return translate(ESP_ERRORS.get(error, ESP_REASONS["failed"]))
