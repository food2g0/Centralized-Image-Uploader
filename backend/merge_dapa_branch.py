"""
One-off migration: merge the "DAPA" branch identity into "DAPA NEW".

Unlike merge_duplicate_branches.py (which merged case/whitespace variants of
the same name created by the now-fixed ORS-delegation bug), this pair is two
genuinely different name strings - not caught by that script on purpose,
since it's not safe to assume two differently-worded names are the same
branch in general (e.g. "Baler 1" vs "Baler 2" are legitimately separate).

Confirmed via a prior read-only scan before running this:
- "DAPA NEW" has the one real Users_db web login account for this branch
  (username usr-00269) and the bulk of upload history (2,976 uploads).
- "DAPA" has zero Users_db accounts, only 38 uploads, with the most recent
  dated the day before this migration ran - i.e. still actively growing.
  Per project notes, the Tkinter desktop app (not this web app, not yet
  rolled out to real users) is the live production system, so these are
  almost certainly coming from that branch's Tkinter install still being
  configured with the old "DAPA" name locally - a mismatch this migration
  does not and cannot fix (it's outside this codebase). It only cleans up
  the data that's already landed under "DAPA" so far; new uploads will keep
  splitting off again under "DAPA" until that branch's Tkinter config is
  corrected at the source.

See merge_duplicate_branches_round2.py for a follow-up scan/merge of the
same pattern found at several other branches.
"""
import datetime
import json
import os

from firebase_admin import firestore
from firebase_admin.firestore import FieldFilter

from app.firebase import db
from app.audit import log_event

CANONICAL = "DAPA NEW"
DUPLICATE = "DAPA"


def migrate_collection(collection: str, duplicate: str, canonical: str) -> list[str]:
    docs = list(db.collection(collection).where(filter=FieldFilter("branch", "==", duplicate)).stream())
    changed_ids = [d.id for d in docs]
    for i in range(0, len(docs), 400):
        chunk = docs[i : i + 400]
        batch = db.batch()
        for d in chunk:
            batch.update(d.reference, {"branch": canonical})
        batch.commit()
    return changed_ids


def main():
    uploads_changed = migrate_collection("Uploaded_Images", DUPLICATE, CANONICAL)
    delete_requests_changed = migrate_collection("Delete_Requests", DUPLICATE, CANONICAL)
    deleted_uploads_changed = migrate_collection("Deleted_Uploads", DUPLICATE, CANONICAL)

    canonical_ref = db.collection("Branches_Index").document(CANONICAL)
    duplicate_ref = db.collection("Branches_Index").document(DUPLICATE)
    duplicate_snap = duplicate_ref.get()
    duplicate_data = duplicate_snap.to_dict() if duplicate_snap.exists else {}
    duplicate_corps = (duplicate_data or {}).get("corporations", [])
    if duplicate_corps:
        canonical_ref.set(
            {
                "corporations": firestore.ArrayUnion(duplicate_corps),
                "last_updated": datetime.datetime.now(datetime.timezone.utc),
            },
            merge=True,
        )
    duplicate_ref.delete()

    log_event(
        actor="system_branch_merge",
        action="branch_duplicate_merged",
        details={
            "canonical": CANONICAL,
            "duplicate": DUPLICATE,
            "uploads_changed": len(uploads_changed),
            "delete_requests_changed": len(delete_requests_changed),
            "deleted_uploads_changed": len(deleted_uploads_changed),
        },
    )

    result = {
        "canonical": CANONICAL,
        "duplicate": DUPLICATE,
        "uploads_changed_ids": uploads_changed,
        "delete_requests_changed_ids": delete_requests_changed,
        "deleted_uploads_changed_ids": deleted_uploads_changed,
    }
    print(
        f"Merged {DUPLICATE!r} -> {CANONICAL!r}: "
        f"uploads={len(uploads_changed)} delete_requests={len(delete_requests_changed)} "
        f"deleted_uploads={len(deleted_uploads_changed)}"
    )

    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dapa_merge_log.json")
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"Full doc_id log written to {log_path}")


if __name__ == "__main__":
    main()
