"""
Debug what branches are loaded for Group 3
"""

from firebase_config import db, get_branches_from_index
from corporations import group3_corporations

print("🔍 Debugging Group 3 branch loading...\n")

print("=" * 70)
print("1. Get branches from index (using get_branches_from_index)")
print("=" * 70)

branches_from_index = get_branches_from_index(list(group3_corporations))
print(f"\nBranches from index: {len(branches_from_index)} total")
print(f"Is CALINOG in the list? {'✅ YES' if 'CALINOG' in branches_from_index else '❌ NO'}")

if 'CALINOG' not in branches_from_index:
    print("\nSearching for similar names...")
    for b in branches_from_index:
        if 'CALIN' in b.upper() or 'calin' in b.lower():
            print(f"  • {b}")

print("\nFirst 20 branches from index:")
for b in sorted(branches_from_index)[:20]:
    print(f"  • {b}")

print("\n" + "=" * 70)
print("2. Check hidden branches filter")
print("=" * 70)

hidden_branches = {
    'Glorietta 4', 'Naga', 'Alicia New', 'Dagupan', 'Del Carmen',
    'Sunshine Mall', 'Felisa', 'Hinigaran', 'San Juan Taytay', 'Himamaylan',
    'Aklan', 'Mapalad', 'Bacolod Eastside', 'Tagum 2', 'Azalea', 'Baybay City',
    'CADIZ', 'BACOLOD HOMESITE', 'MUZON', 'SUBIC ZAMBALES', 'ISABELA NEGROS', 'JUBAN'
}

# Apply the same filtering logic as in the code
hidden_lower = {b.lower().strip() for b in hidden_branches}
filtered = [b for b in branches_from_index if b.lower().strip() not in hidden_lower]

print(f"\nBefore filtering: {len(branches_from_index)} branches")
print(f"After filtering: {len(filtered)} branches")
print(f"Is CALINOG in filtered list? {'✅ YES' if 'CALINOG' in filtered else '❌ NO'}")

if 'CALINOG' not in filtered:
    print("\n❌ CALINOG is missing!")
    print("\nChecking if it's in the hidden list (case-insensitive)...")
    if 'calinog' in hidden_lower:
        print("  YES - CALINOG is in the hidden branches!")
    else:
        print("  NO - CALINOG should not be hidden")
        print("\nChecking if CALINOG is in the branches from index...")
        if 'CALINOG' in branches_from_index:
            print("  YES - It's in the index")
        else:
            print("  NO - It's NOT in the index from database!")

print("\nFiltered branches (first 20):")
for b in sorted(filtered)[:20]:
    print(f"  • {b}")
