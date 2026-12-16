"""
One-off migration, round 3: merge the two lower-confidence pairs flagged but
not auto-merged in merge_duplicate_branches_round2.py, after explicit
user confirmation that these are the same physical branch:

- QUIRINO JOYAS -> QUIRINO (SAN RAMON PLATINUM) - QUIRINO JOYAS had no
  Users_db account and 22 uploads, most recent Dec 7; QUIRINO has the real
  account for this branch.
- BOMBON -> Bombon Tabaco (KING-ASIA GROUP) - BOMBON had no Users_db account
  and 107 uploads, most recent Dec 14; Bombon Tabaco has the real account.

Same underlying cause as every other pair merged this week: the Tkinter
desktop app at each of these two branches is still locally configured with
the old/short name, so (same caveat as every prior round) this only cleans
up what's already landed under the old name - new uploads will keep
splitting off again until each branch's Tkinter config is corrected at the
source, which is outside this codebase.
"""
import datetime
import json
import os

from firebase_admin import firestore
from firebase_admin.firestore import FieldFilter

from app.firebase import db
from app.audit import log_event

PAIRS = [
    ("QUIRINO", "QUIRINO JOYAS"),
    ("Bombon Tabaco", "BOMBON"),
]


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


def merge_pair(canonical: str, duplicate: str) -> dict:
    uploads_changed = migrate_collection("Uploaded_Images", duplicate, canonical)
    delete_requests_changed = migrate_collection("Delete_Requests", duplicate, canonical)
    deleted_uploads_changed = migrate_collection("Deleted_Uploads", duplicate, canonical)

    canonical_ref = db.collection("Branches_Index").document(canonical)
    duplicate_ref = db.collection("Branches_Index").document(duplicate)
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
            "canonical": canonical,
            "duplicate": duplicate,
            "uploads_changed": len(uploads_changed),
            "delete_requests_changed": len(delete_requests_changed),
            "deleted_uploads_changed": len(deleted_uploads_changed),
        },
    )

    return {
        "canonical": canonical,
        "duplicate": duplicate,
        "uploads_changed_ids": uploads_changed,
        "delete_requests_changed_ids": delete_requests_changed,
        "deleted_uploads_changed_ids": deleted_uploads_changed,
    }


def main():
    results = []
    for canonical, duplicate in PAIRS:
        print(f"Merging {duplicate!r} -> {canonical!r} ...")
        result = merge_pair(canonical, duplicate)
        print(
            f"  uploads={len(result['uploads_changed_ids'])} "
            f"delete_requests={len(result['delete_requests_changed_ids'])} "
            f"deleted_uploads={len(result['deleted_uploads_changed_ids'])}"
        )
        results.append(result)

    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "branch_merge_log_round3.json")
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nDone. Full doc_id log written to {log_path}")


if __name__ == "__main__":
    main()
