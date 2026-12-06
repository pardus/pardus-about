"""Entry points of the Boot Health module for the UI (#12).

The module runs in separate steps so the UI decides when the password
prompt appears (docs/mimari.md, decision 6):

    state = collect_state()                 # no root, fast
    result = evaluate(state)                # shown right away
    # only after the user asks for it, in a worker thread:
    esp, reason = read_esp()                # pkexec: waits for a password
    result = evaluate(add_esp(state, esp))

Nothing here raises for an expected failure: a cancelled or denied
prompt leaves "esp" null, and the rules then report esp_not_checked.
"""

import json
import os
import subprocess

from . import collect, rules

# Must match org.freedesktop.policykit.exec.path in
# polkit/tr.org.pardus.pkexec.pardus-about.boot-health.policy.
INSTALLED_HELPER = "/usr/share/pardus/pardus-about/src/BootHealthHelper.py"
# src/util/boothealth/check.py -> src/BootHealthHelper.py, for running
# from a checkout.
DEV_HELPER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))),
    "BootHealthHelper.py",
)

# pkexec(1): 126 when the user dismissed the dialog, 127 when not
# authorized or on error. The helper itself always exits 0.
PKEXEC_DISMISSED = 126
PKEXEC_NOT_AUTHORIZED = 127

REASON_CANCELLED = "cancelled"
REASON_DENIED = "denied"
REASON_FAILED = "failed"


def helper_path():
    """The installed helper if present, else the one in the checkout."""
    if os.path.isfile(INSTALLED_HELPER):
        return INSTALLED_HELPER
    return DEV_HELPER


def collect_state(root="/", kernel_release=None):
    """Everything readable without root; "esp" is null."""
    return collect.collect(root, kernel_release=kernel_release)


def read_esp(run=subprocess.run, helper=None):
    """Run the helper through pkexec. Returns (esp, None) or (None, reason).

    Blocks until the user answers the password prompt: call it from a
    worker thread (Gio.Task in the UI), never from the GTK main loop.
    run is replaceable so tests never start pkexec.
    """
    command = ["pkexec", helper or helper_path()]
    try:
        done = run(command, capture_output=True, check=False)
    except OSError:
        # pkexec itself is missing.
        return None, REASON_FAILED
    if done.returncode == PKEXEC_DISMISSED:
        return None, REASON_CANCELLED
    if done.returncode == PKEXEC_NOT_AUTHORIZED:
        return None, REASON_DENIED
    if done.returncode != 0:
        return None, REASON_FAILED
    try:
        esp = json.loads(done.stdout)
    except (ValueError, UnicodeDecodeError):
        return None, REASON_FAILED
    if not isinstance(esp, dict) or not isinstance(esp.get("files"), list):
        return None, REASON_FAILED
    return esp, None


def add_esp(state, esp):
    """A copy of state with "esp" set; state itself is not changed."""
    combined = dict(state)
    combined["esp"] = esp
    return combined


def evaluate(state):
    """Findings for a state object (rules.evaluate)."""
    return rules.evaluate(state)
