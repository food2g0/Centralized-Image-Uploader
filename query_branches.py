"""
Script to list all branches for a specific corporation
"""

from firebase_config import db

def get_branches_for_corporation(corporation_name):
    """Get all unique branches for a corporation"""
    try:
        print(f"\n🔍 Querying branches for: {corporation_name}\n")

        branches_set = set()

        # Query all documents for this corporation
        docs = db.collection("Uploaded_Images").where("corporations", "==", corporation_name).select(["branch"]).stream()

        for doc in docs:
            data = doc.to_dict()
            if data and "branch" in data:
                branch = data.get("branch", "").strip()
                if branch:
                    branches_set.add(branch)

        # Sort and display
        branches_list = sorted(list(branches_set))

        print(f"✅ Found {len(branches_list)} unique branches for {corporation_name}:\n")

        for i, branch in enumerate(branches_list, 1):
            print(f"{i:3d}. {branch}")

        print(f"\n📊 Total: {len(branches_list)} branches")

        return branches_list

    except Exception as e:
        print(f"❌ Error: {e}")
        return []

if __name__ == "__main__":
    # Query for ALEXITE (J) corporation
    branches = get_branches_for_corporation("ALEXITE (J)")
