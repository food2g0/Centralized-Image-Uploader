"""
Test that search functionality works for branches
"""

from corporations import group1_corporations, group2_corporations, group3_corporations

def test_search_filter(branches_list, search_query):
    """Test the search filter logic"""
    query = search_query.strip().lower()
    if query:
        filtered = [branch for branch in sorted(branches_list) if query in branch.lower()]
    else:
        filtered = sorted(branches_list)
    return filtered

# Test with Group 3 and search for "calinog"
print("Testing branch search functionality...\n")

print("=" * 60)
print("GROUP 3 - SEARCH TEST")
print("=" * 60)

group3_branches = list(group3_corporations)  # This would be replaced with actual branch list from database

# Simulate database query
from firebase_config import db

branches_set = set()
for corp in group3_corporations:
    try:
        docs = db.collection("Uploaded_Images").where("corporations", "==", corp).select(["branch"]).limit(500).stream()
        for doc in docs:
            data = doc.to_dict()
            if data and "branch" in data:
                branch = data.get("branch", "").strip()
                if branch:
                    branches_set.add(branch)
    except:
        pass

branches_list = sorted(list(branches_set))

print(f"\nTotal branches in Group 3: {len(branches_list)}")

# Test searches
test_queries = ["", "calinog", "CALINOG", "calin", "bag", "pan"]

for query in test_queries:
    results = test_search_filter(branches_list, query)
    print(f"\n  Search: '{query}'")
    print(f"  Results: {len(results)} branches found")
    if query.lower() == "calinog":
        if results:
            print(f"  ✅ CALINOG found: {results}")
        else:
            print(f"  ❌ CALINOG NOT found!")
            # Debug - check if it's in the list
            if "CALINOG" in branches_list or "calinog" in [b.lower() for b in branches_list]:
                print(f"     But it IS in the branches list!")
            else:
                print(f"     And it's NOT in the branches list either!")
