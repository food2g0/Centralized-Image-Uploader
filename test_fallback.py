"""
Test the fallback branch loading method
"""

from firebase_config import db
from corporations import group3_corporations

print("🔍 Testing fallback branch loading for Group 3...\n")

print("Fallback: Query Uploaded_Images directly\n")

branches_set = set()
corp_list = list(group3_corporations)

print(f"Querying {len(corp_list)} Group 3 corporations...")
print(f"First 3: {corp_list[:3]}\n")

# Test with first 10 corporations
for i, corp in enumerate(corp_list[:10], 1):
    try:
        docs = db.collection("Uploaded_Images").where("corporations", "==", corp).select(["branch"]).limit(500).stream()

        count = 0
        for doc in docs:
            data = doc.to_dict()
            if data and "branch" in data:
                branch = data.get("branch", "").strip()
                if branch:
                    branches_set.add(branch)
                    count += 1

        print(f"  {i:2d}. {corp:<30} - Found {count} branches")

    except Exception as e:
        print(f"  {i:2d}. {corp:<30} - Error: {e}")

print(f"\n✅ Total unique branches found: {len(branches_set)}")
print(f"Is CALINOG in the list? {'✅ YES' if 'CALINOG' in branches_set else '❌ NO'}")

print("\nBranches found:")
for b in sorted(branches_set):
    print(f"  • {b}")
