"""
Check why CALINOG is not showing in Group 3 admin
"""

from firebase_config import db
from corporations import group3_corporations

print("🔍 Checking CALINOG visibility in Group 3...\n")

print("=" * 70)
print("1. Check if CALINOG exists in database")
print("=" * 70)

docs = db.collection("Uploaded_Images").where("branch", "==", "CALINOG").limit(5).stream()
count = 0
for doc in docs:
    count += 1
    data = doc.to_dict()
    print(f"\n✅ Found document {count}:")
    print(f"   Branch: {data.get('branch')}")
    print(f"   Corporation: {data.get('corporations')}")
    print(f"   Transaction Type: {data.get('transaction_type')}")

if count == 0:
    print("❌ CALINOG not found in database")

print(f"\nTotal documents found: {count}\n")

print("=" * 70)
print("2. Check if ALEXITE (J) is in Group 3")
print("=" * 70)

corp_upper = "ALEXITE (J)".upper()
group3_upper = {c.upper() for c in group3_corporations}

print(f"\nLooking for: {corp_upper}")
print(f"In Group 3: {'✅ YES' if corp_upper in group3_upper else '❌ NO'}")

print("\nGroup 3 Corporations:")
for corp in sorted(group3_corporations):
    print(f"  • {corp}")

print("\n" + "=" * 70)
print("3. Check if CALINOG is in hidden branches")
print("=" * 70)

hidden_branches = {
    'Glorietta 4', 'Naga', 'Alicia New', 'Dagupan', 'Del Carmen',
    'Sunshine Mall', 'Felisa', 'Hinigaran', 'San Juan Taytay', 'Himamaylan',
    'Aklan', 'Mapalad', 'Bacolod Eastside', 'Tagum 2', 'Azalea', 'Baybay City',
    'CADIZ', 'BACOLOD HOMESITE', 'MUZON', 'SUBIC ZAMBALES', 'ISABELA NEGROS', 'JUBAN'
}

hidden_upper = {b.upper() for b in hidden_branches}
print(f"\nIs CALINOG hidden? {'❌ YES (HIDDEN)' if 'CALINOG' in hidden_upper else '✅ NO'}")
