"""
One-off migration, round 2: merge branch-name duplicates found by a follow-up
scan after the DAPA/DAPA NEW merge (see merge_dapa_branch.py, and
merge_duplicate_branches.py for the original 11 case-variant pairs).

Two categories merged here, both confirmed via a read-only scan beforehand:

1. Re-emerged case/whitespace duplicates: CALABANGA, CAVITE ST., SUCAT, and
   TANDANG SORA (4 of the original 11 merged pairs) came back as separate
   Branches_Index docs with a handful of fresh uploads each, days after the
   original merge deleted them. Per project notes the Tkinter desktop app is
   still the live production system, so this means Tkinter's local branch
   config at these specific 4 branches is still using the old casing and
   will keep recreating the duplicate on every future upload too - this
   migration only cleans up what's landed so far, same caveat as DAPA.

2. PINAGSAMA -> PINAGSAMA NEW: confirmed same "no web account" + "X vs X
   NEW" pattern as DAPA -> DAPA NEW (PINAGSAMA has zero Users_db accounts
   and 45 uploads, most dated within the last 2 days; PINAGSAMA NEW has the
   one real account for this branch under the same SAFELOCK corporation).

Explicitly NOT merged by this script (flagged for the user instead, not
auto-merged, since the evidence is weaker or points the other way):
- QUIRINO vs QUIRINO JOYAS (SAN RAMON PLATINUM) - QUIRINO JOYAS has no
  account but there's no numbering scheme (no "Quirino 2") to rule out it
  being a genuinely separate sub-branch, unlike the confirmed cases above.
- BOMBON vs Bombon Tabaco (KING-ASIA GROUP) - same reasoning, no numbering
  scheme either way to confirm or rule out.
- SANTIAGO 1 vs Santiago (METROGOLD STAR) - NOT a duplicate: Santiago 2 also
  exists with its own account, confirming Santiago 1/2 are legitimately
  separate numbered branches (same pattern as Baler 1/Baler 2) that simply
  never got a Users_db web account created - a different problem
  (missing account), not a data duplicate, so left alone entirely.
"""
import datetime
import json
import os

from firebase_admin import firestore
from firebase_admin.firestore import FieldFilter

from app.firebase import db
from app.audit import log_event

PAIRS = [
    ("Calabanga", "CALABANGA"),
    ("Cavite St.", "CAVITE ST."),
    ("Sucat", "SUCAT"),
    ("Tandang Sora", "TANDANG SORA"),
    ("PINAGSAMA NEW", "PINAGSAMA"),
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

    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "branch_merge_log_round2.json")
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nDone. Full doc_id log written to {log_path}")


if __name__ == "__main__":
    main()
