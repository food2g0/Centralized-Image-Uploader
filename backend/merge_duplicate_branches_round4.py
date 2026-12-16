"""
One-off migration, round 4: merge "SANTIAGO 1" into "Santiago".

Round 2's notes incorrectly ruled this one out as a legitimate separate
numbered branch (reasoning: "Santiago 2" also exists with its own real
account, same pattern as Baler 1/Baler 2). The branch's own admin has since
confirmed "Santiago" and "Santiago 1" are the same physical branch -
"Santiago 2" is a different, genuinely separate branch and is NOT part of
this merge.

This fits the same signature as every other confirmed duplicate merged this
week: "SANTIAGO 1" has zero Users_db accounts (confirmed again right before
running this) - i.e. created via the now-fixed ORS-delegated-login bug
(ors_auth_client.py), not a real branch with its own account like Santiago
and Santiago 2 both have.
"""
import datetime
import json
import os

from firebase_admin import firestore
from firebase_admin.firestore import FieldFilter

from app.firebase import db
from app.audit import log_event

CANONICAL = "Santiago"
DUPLICATE = "SANTIAGO 1"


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

    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "branch_merge_log_round4.json")
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"Full doc_id log written to {log_path}")


if __name__ == "__main__":
    main()
