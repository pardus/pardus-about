"""Boot Health summary in the system report archive (#13).

pardus-about's system report is generated as root through pkexec
(ActionsAsk.py report). Decision 3 of docs/mimari.md: the report also
gets boot_health.json, so the EFI partition is read with the same
permission and no second password is asked.

The file has the same shape as the output of "python3 -m util.boothealth":
{"state", "result", "esp_error"}. Nothing here may make the report fail:
any error ends up in the file instead.
"""

import json

from . import check


def build(read_esp, root="/"):
    """State and findings, with the ESP read by read_esp() (or None)."""
    state = check.collect_state(root)
    esp_error = None
    try:
        esp = read_esp()
    except Exception:
        esp = None
    if esp is None:
        esp_error = check.REASON_FAILED
    state = check.add_esp(state, esp)
    return {
        "state": state,
        "result": check.evaluate(state),
        "esp_error": esp_error,
    }


def write(path, read_esp, root="/"):
    """Write boot_health.json to path; never raises for a module error."""
    try:
        data = build(read_esp, root)
    except Exception as error:
        data = {"error": "{}: {}".format(type(error).__name__, error)}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    return data
