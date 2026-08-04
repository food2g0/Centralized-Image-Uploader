"""
One-time Migration Script: Create Head_Office_Index Collection
===============================================================
This script reads all existing head_office_uploads and creates a lightweight
Head_Office_Index collection for fast department/transaction lookups.

Run this ONCE after implementing the optimization.
Your existing data will NOT be modified or deleted.

Usage: python migrate_head_office_index.py
"""

from firebase_config import db
import datetime


def sanitize_doc_id(name):
    """Sanitize a string to be used as a Firebase document ID.
    Firebase doesn't allow / in document IDs.
    """
    if not name:
        return name
    return name.replace("/", "-").replace("\\", "-")


def migrate_head_office_index():
    """
    Scan head_office_uploads collection and create Head_Office_Index entries.
    This is a one-time operation that will significantly speed up head office dashboard loading.
    """
    print("=" * 60)
    print("HEAD OFFICE INDEX MIGRATION")
    print("=" * 60)
    print("\nThis will create a Head_Office_Index collection from your existing uploads.")
    print("Your existing data will NOT be modified or deleted.\n")
    
    confirm = input("Do you want to proceed? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Migration cancelled.")
        return
    
    print("\n🔄 Starting migration...")
    
    try:
        # Use batched approach with limit to avoid timeout
        batch_size = 5000
        departments_data = {}  # department -> {transactions: {trans_type: count}, total_count}
        total_docs = 0
        last_doc = None
        
        print("📖 Reading existing head office uploads in batches...")
        
        while True:
            # Build query with pagination
            query = db.collection("head_office_uploads").order_by("__name__").limit(batch_size)
            
            if last_doc:
                query = query.start_after(last_doc)
            
            docs = list(query.stream())
            
            if not docs:
                break  # No more documents
            
            for doc in docs:
                total_docs += 1
                data = doc.to_dict()
                
                if data:
                    department = data.get("department", "").strip()
                    transaction_type = data.get("transaction_type", "").strip()
                    
                    if department:
                        if department not in departments_data:
                            departments_data[department] = {
                                "transactions": {},
                                "total_count": 0
                            }
                        departments_data[department]["total_count"] += 1
                        
                        if transaction_type:
                            if transaction_type not in departments_data[department]["transactions"]:
                                departments_data[department]["transactions"][transaction_type] = 0
                            departments_data[department]["transactions"][transaction_type] += 1
                
                last_doc = doc
            
            print(f"   Processed {total_docs} documents, found {len(departments_data)} unique departments...")
            
            # If we got fewer docs than batch_size, we're done
            if len(docs) < batch_size:
                break
        
        print(f"\n✅ Scanned {total_docs} documents")
        print(f"✅ Found {len(departments_data)} unique departments")
        
        # Create Head_Office_Index entries
        print("\n📝 Creating Head_Office_Index collection...")
        
        created_count = 0
        for department, info in departments_data.items():
            try:
                # Sanitize department name for document ID (Firebase doesn't allow /)
                doc_id = sanitize_doc_id(department)
                doc_ref = db.collection("Head_Office_Index").document(doc_id)
                doc_ref.set({
                    "department": department,  # Store original name
                    "doc_id": doc_id,  # Store sanitized ID for lookups
                    "transaction_types": list(info["transactions"].keys()),
                    "transaction_counts": info["transactions"],
                    "total_count": info["total_count"],
                    "created_at": datetime.datetime.now(),
                    "last_updated": datetime.datetime.now()
                })
                created_count += 1
                
                if created_count % 5 == 0:
                    print(f"   Created {created_count} / {len(departments_data)} index entries...")
                    
            except Exception as e:
                print(f"   ⚠️ Error creating index for {department}: {e}")
        
        print(f"\n{'=' * 60}")
        print(f"✅ MIGRATION COMPLETE!")
        print(f"{'=' * 60}")
        print(f"   Documents scanned: {total_docs}")
        print(f"   Departments indexed: {created_count}")
        print(f"\nYour Head Office dashboard will now load much faster when:")
        print("   - Opening the images view (no more scanning all documents)")
        print("   - Selecting departments (instant department list)")
        print("   - Loading transaction types (cached in index)")
        
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    migrate_head_office_index()
