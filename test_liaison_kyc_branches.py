"""
Test which branches are loaded for Liaison-Compliance KYC view
"""

from firebase_config import db
from corporations import group1_corporations, group2_corporations, group3_corporations

print("🔍 Testing Liaison-Compliance KYC branch loading...\n")

groups = {
    "Group 1": group1_corporations,
    "Group 2": group2_corporations,
    "Group 3": group3_corporations,
}

for group_name, corporations in groups.items():
    print(f"\n{'='*60}")
    print(f"  {group_name.upper()}")
    print(f"{'='*60}")

    branches_set = set()

    # For each corporation in the group, get all branches
    for corp in sorted(corporations):
        try:
            docs = db.collection("Uploaded_Images").where("corporations", "==", corp).select(["branch"]).limit(500).stream()

            for doc in docs:
                data = doc.to_dict()
                if data and "branch" in data:
                    branch = data.get("branch", "").strip()
                    if branch:
                        branches_set.add(branch)
        except Exception as e:
            print(f"  ⚠️  Error querying {corp}: {e}")
            continue

    # Sort and display
    branches_list = sorted(branches_set)
    print(f"\n✅ Total branches found: {len(branches_list)}")
    print(f"\nBranches:")
    for i, branch in enumerate(branches_list, 1):
        print(f"  {i:3d}. {branch}")

print(f"\n{'='*60}")
print("✅ Test complete!")
