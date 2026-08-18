"""
One-time Migration Script: Seed Transaction_Types Collection
=============================================================
This script creates the initial Transaction_Types collection in Firebase
from the existing hardcoded transaction types.

Run this ONCE to populate the collection. After this, Super Admin can
manage transaction types dynamically.

Usage: python migrate_transaction_types.py
"""

from firebase_config import db
import datetime


# Existing transaction types from dashboard.py
INITIAL_TRANSACTION_TYPES = [
    {"name": "Money Changer Buy", "lotes_required": True},
    {"name": "Palawan Sendout", "lotes_required": True},
    {"name": "Palawan Payout", "lotes_required": True},
    {"name": "Money Changer Sell", "lotes_required": True},
    {"name": "Cars & Motors", "lotes_required": True},
    {"name": "Auction Sales", "lotes_required": True},
    {"name": "KYC Individual Records", "lotes_required": True},
    {"name": "KYC Corporate Records", "lotes_required": True},
    {"name": "RIA In", "lotes_required": True},
    {"name": "RIA Out", "lotes_required": True},
    {"name": "Gcash In", "lotes_required": True},
    {"name": "Gcash Out", "lotes_required": True},
    {"name": "i2i In", "lotes_required": True},
    {"name": "i2i Out", "lotes_required": True},
    {"name": "Palawan Pay In", "lotes_required": True},
    {"name": "Palawan Pay Out", "lotes_required": True},
    {"name": "Jewelry New", "lotes_required": True},
    {"name": "Jewelry Renew", "lotes_required": True},
    {"name": "Jewelry Redeem", "lotes_required": True},
    {"name": "Storage New", "lotes_required": True},
    {"name": "Storage Renew", "lotes_required": True},
    {"name": "Storage Redeem", "lotes_required": True},
    {"name": "Cars & Motors New", "lotes_required": True},
    {"name": "Cars & Motors Renew", "lotes_required": True},
    {"name": "Cars & Motors Redeem", "lotes_required": True},
]


def migrate_transaction_types():
    """
    Seed the Transaction_Types collection with initial data.
    """
    print("=" * 60)
    print("TRANSACTION TYPES MIGRATION")
    print("=" * 60)
    print("\nThis will create the Transaction_Types collection from existing types.")
    print("Existing entries will be skipped (no duplicates).\n")
    
    confirm = input("Do you want to proceed? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Migration cancelled.")
        return
    
    print("\n🔄 Starting migration...")
    
    try:
        # Check existing transaction types
        existing_docs = list(db.collection("Transaction_Types").stream())
        existing_names = set()
        for doc in existing_docs:
            data = doc.to_dict()
            if data:
                existing_names.add(data.get("name", ""))
        
        print(f"📖 Found {len(existing_names)} existing transaction types")
        
        created_count = 0
        skipped_count = 0
        
        for i, trans_type in enumerate(INITIAL_TRANSACTION_TYPES, 1):
            name = trans_type["name"]
            
            if name in existing_names:
                print(f"   ⏭️ Skipped (exists): {name}")
                skipped_count += 1
                continue
            
            try:
                db.collection("Transaction_Types").add({
                    "name": name,
                    "lotes_required": trans_type["lotes_required"],
                    "order": i,
                    "active": True,
                    "created_at": datetime.datetime.now(),
                    "created_by": "Migration Script"
                })
                created_count += 1
                print(f"   ✅ Created: {name}")
                
            except Exception as e:
                print(f"   ⚠️ Error creating {name}: {e}")
        
        print(f"\n{'=' * 60}")
        print(f"✅ MIGRATION COMPLETE!")
        print(f"{'=' * 60}")
        print(f"   Created: {created_count}")
        print(f"   Skipped: {skipped_count}")
        print(f"\nTransaction types are now managed via Firebase!")
        print("Super Admin can add/edit/delete types without app updates.")
        
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    migrate_transaction_types()
