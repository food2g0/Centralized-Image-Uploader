"""
One-time Migration Script: Create Branches_Index Collection
============================================================
This script reads all existing uploads and creates a lightweight
Branches_Index collection for fast branch lookups.

Run this ONCE after implementing the optimization.
Your existing data will NOT be modified or deleted.

Usage: python migrate_branches_index.py
"""

from firebase_config import db
import datetime


def migrate_branches_index():
    """
    Scan Uploaded_Images collection and create Branches_Index entries.
    This is a one-time operation that will significantly speed up admin dashboard loading.
    """
    print("=" * 60)
    print("BRANCHES INDEX MIGRATION")
    print("=" * 60)
    print("\nThis will create a Branches_Index collection from your existing uploads.")
    print("Your existing data will NOT be modified or deleted.\n")
    
    confirm = input("Do you want to proceed? (yes/no): ").strip().lower()
    if confirm != "yes":
        print("Migration cancelled.")
        return
    
    print("\n🔄 Starting migration...")
    
    try:
        # Use batched approach with limit to avoid timeout
        batch_size = 5000
        branches_data = {}  # branch_name -> {corporation, count}
        total_docs = 0
        last_doc = None
        
        print("📖 Reading existing uploads in batches...")
        
        while True:
            # Build query with pagination
            query = db.collection("Uploaded_Images").order_by("__name__").limit(batch_size)
            
            if last_doc:
                query = query.start_after(last_doc)
            
            docs = list(query.stream())
            
            if not docs:
                break  # No more documents
            
            for doc in docs:
                total_docs += 1
                data = doc.to_dict()
                
                if data:
                    branch = data.get("branch", "").strip()
                    corporation = data.get("corporations", "").strip()
                    
                    if branch:
                        if branch not in branches_data:
                            branches_data[branch] = {
                                "corporation": corporation,
                                "count": 0
                            }
                        branches_data[branch]["count"] += 1
                
                last_doc = doc
            
            print(f"   Processed {total_docs} documents, found {len(branches_data)} unique branches...")
            
            # If we got fewer docs than batch_size, we're done
            if len(docs) < batch_size:
                break
        
        print(f"\n✅ Scanned {total_docs} documents")
        print(f"✅ Found {len(branches_data)} unique branches")
        
        # Create Branches_Index entries
        print("\n📝 Creating Branches_Index collection...")
        
        created_count = 0
        for branch_name, info in branches_data.items():
            try:
                # Use branch name as document ID for easy lookup
                doc_ref = db.collection("Branches_Index").document(branch_name)
                doc_ref.set({
                    "branch": branch_name,
                    "corporation": info["corporation"],
                    "image_count": info["count"],
                    "created_at": datetime.datetime.now(),
                    "last_updated": datetime.datetime.now()
                })
                created_count += 1
                
                if created_count % 10 == 0:
                    print(f"   Created {created_count}/{len(branches_data)} index entries...")
                    
            except Exception as e:
                print(f"❌ Error creating index for '{branch_name}': {e}")
        
        print(f"\n{'=' * 60}")
        print("MIGRATION COMPLETE!")
        print(f"{'=' * 60}")
        print(f"📊 Total documents scanned: {total_docs}")
        print(f"📊 Branches indexed: {created_count}")
        print(f"\n✅ Your admin dashboard will now load much faster!")
        print(f"✅ Old data is preserved - no changes made to Uploaded_Images.")
        
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        print("Your existing data is safe. Please try again or contact support.")


if __name__ == "__main__":
    migrate_branches_index()
