"""
Script to extract all branches from Group 1's corporations in the database
Run this to get the list of branches that Group 1 actually has access to
"""

from firebase_config import db
from corporations import group1_corporations

def extract_group1_branches():
    """Extract all unique branches from Group 1's corporations"""
    try:
        print(f"🔍 Extracting branches from Group 1's {len(group1_corporations)} corporations...")
        print("This may take a moment...\n")

        branches_set = set()

        # Query all documents for Group 1's corporations
        for i, corp in enumerate(group1_corporations):
            try:
                docs = db.collection("Uploaded_Images").where("corporations", "==", corp).select(["branch"]).stream()

                for doc in docs:
                    data = doc.to_dict()
                    if data and "branch" in data:
                        branch = data.get("branch", "").strip()
                        if branch:
                            branches_set.add(branch)

                if (i + 1) % 10 == 0:
                    print(f"✅ Processed {i + 1}/{len(group1_corporations)} corporations | Found {len(branches_set)} unique branches so far")

            except Exception as e:
                print(f"⚠️ Error processing {corp}: {e}")
                continue

        # Sort the branches
        branches_list = sorted(list(branches_set))

        print(f"\n✅ Extraction complete!")
        print(f"📊 Total unique branches found: {len(branches_list)}\n")

        # Print as Python set
        print("=" * 70)
        print("Copy this code into corporations.py:")
        print("=" * 70)
        print("\ngroup1_branches = {")
        for i, branch in enumerate(branches_list):
            if (i + 1) % 3 == 0:
                print(f"    '{branch}',")
            else:
                print(f"    '{branch}',", end=" ")
        print("\n}\n")

        # Also print as a simple list for reference
        print("=" * 70)
        print("Branches list:")
        print("=" * 70)
        for branch in branches_list:
            print(f"  • {branch}")

        return branches_list

    except Exception as e:
        print(f"❌ Error: {e}")
        return []

if __name__ == "__main__":
    branches = extract_group1_branches()
    print(f"\n✨ Found {len(branches)} branches for Group 1")
