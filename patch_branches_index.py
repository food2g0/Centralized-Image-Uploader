"""
One-time Patch Script: Fix Branches_Index Collection
======================================================
migrate_branches_index.py originally wrote a singular "corporation" (string)
field to each Branches_Index document, but the dashboard's
get_branches_from_index() reads a plural "corporations" (array) field.

Only branches that received a NEW upload after update_branch_index() started
running (which correctly writes "corporations" via ArrayUnion) ever got that
field. Every other branch is invisible to the admin dashboard.

This script backfills the missing "corporations" array field for any
Branches_Index document that only has the legacy "corporation" field,
using that existing value. It does not touch Uploaded_Images.

Usage: python patch_branches_index.py
"""

import os
from firebase_config import db, firestore


def patch_branches_index():
    print("=" * 60)
    print("BRANCHES INDEX PATCH")
    print("=" * 60)
    print("\nThis will backfill the missing 'corporations' array field")
    print("on Branches_Index documents that only have the legacy")
    print("singular 'corporation' field. No other data will be changed.\n")

    if os.environ.get("PATCH_CONFIRM") == "yes":
        confirm = "yes"
    else:
        confirm = input("Do you want to proceed? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Patch cancelled.")
        return

    print("\nScanning Branches_Index...")

    docs = list(db.collection("Branches_Index").stream())
    print(f"Found {len(docs)} branch index documents.\n")

    patched = 0
    already_ok = 0
    skipped = 0

    for doc in docs:
        data = doc.to_dict() or {}
        existing = data.get("corporations")

        if isinstance(existing, list) and existing:
            already_ok += 1
            continue

        legacy_corp = (data.get("corporation") or "").strip()
        if not legacy_corp:
            skipped += 1
            print(f"  SKIP '{doc.id}': no legacy 'corporation' value to backfill from")
            continue

        try:
            db.collection("Branches_Index").document(doc.id).update({
                "corporations": firestore.ArrayUnion([legacy_corp])
            })
            patched += 1
            print(f"  Patched '{doc.id}' -> corporations: ['{legacy_corp}']")
        except Exception as e:
            print(f"  ERROR patching '{doc.id}': {e}")

    print(f"\n{'=' * 60}")
    print("PATCH COMPLETE")
    print(f"{'=' * 60}")
    print(f"Already had 'corporations' array: {already_ok}")
    print(f"Patched with backfilled value:    {patched}")
    print(f"Skipped (no data to backfill):    {skipped}")


if __name__ == "__main__":
    patch_branches_index()
