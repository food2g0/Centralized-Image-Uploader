"""
Server-side minimum-version check for the Tkinter desktop app's login flow.

main.py already has a "mandatory" self-updater that checks GitHub releases
on every launch and refuses to proceed to login_gui.py with an out-of-date
version - but it deliberately fails OPEN on any network/GitHub-API problem
(see run_updater()'s UpdaterError handler), so an install that never
successfully completes that check (offline at the time, GitHub rate-limited,
or - most likely for branches still showing up as stale after a push - an
install old enough to predate that updater logic entirely) can still reach
login_gui.py and log in indefinitely.

This is a second, independent floor: a minimum version stored in Firestore
(App_Config/tkinter_version, field min_version), checked right before any
login attempt. Unlike the GitHub-based check, this doesn't depend on
GitHub being reachable - only on Firestore, which login already requires
anyway - so it can't be bypassed by an old build that never runs the
updater's own check. It fails OPEN only if Firestore itself can't be
reached or the config doc doesn't exist (same reasoning as the updater: a
broken check blocking every branch from logging in at all is worse than
letting an old version through until the check works again).
"""
from packaging import version as _version

from firebase_config import db

CONFIG_DOC = ("App_Config", "tkinter_version")


def _local_version() -> str:
    import os
    import sys

    if getattr(sys, "frozen", False):
        app_dir = os.path.dirname(sys.executable)
    else:
        app_dir = os.path.dirname(os.path.abspath(__file__))
    version_file = os.path.join(app_dir, "version.txt")
    try:
        with open(version_file, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if content:
                return content
    except Exception as e:
        print(f"[version_gate.py] Could not read version.txt: {e}")
    return "0.0.0"


def check_minimum_version():
    """Returns (blocked: bool, local_version: str, min_version: str | None,
    message: str | None). blocked is only ever True when a real floor is
    configured in Firestore AND this install is below it - every other
    outcome (no config doc, Firestore unreachable, version unparsable)
    fails open."""
    local = _local_version()
    try:
        collection, doc_id = CONFIG_DOC
        snap = db.collection(collection).document(doc_id).get()
        if not snap.exists:
            return False, local, None, None
        data = snap.to_dict() or {}
        min_version = (data.get("min_version") or "").strip()
        if not min_version:
            return False, local, None, None
        message = data.get("update_message") or (
            f"This version ({local}) is no longer supported.\n"
            f"Please install the latest update before logging in again."
        )
        if _version.parse(local) < _version.parse(min_version):
            return True, local, min_version, message
        return False, local, min_version, None
    except Exception as e:
        print(f"[version_gate.py] Minimum-version check failed open: {e}")
        return False, local, None, None
