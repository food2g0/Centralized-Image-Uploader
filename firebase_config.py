import pyrebase
import firebase_admin
from firebase_admin import credentials, firestore, storage as firebase_storage
import datetime
import os
import sys
import uuid
import mimetypes
import time
import requests


def _app_dir():
    """Directory to resolve bundled files (serviceAccountKey.json, etc.) from.
    A relative path like "serviceAccountKey.json" depends on the process's
    current working directory, which a desktop shortcut's launch isn't
    guaranteed to set to the exe's own folder - that gap is why Firebase
    silently failed to initialize (and every query, including login, failed
    with it) only in the installed build, never in `python main.py` (where
    the CWD naturally is the project folder)."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


firebase_config = {
    "apiKey": "AIzaSyCsynYGglyDldPZ15LniRS-lOvYa50Zyns",
    "authDomain": "records-management-faffa.firebaseapp.com",
    "projectId": "records-management-faffa",
    "storageBucket": "records-management-faffa.firebasestorage.app",
    "messagingSenderId": "344649128709",
    "appId": "1:344649128709:web:b7b02511caaf5633e9356c",
    "measurementId": "G-BHVLRPV7J8",
    "databaseURL": "https://records-management-faffa.firebaseio.com"
}

# ✅ Initialize Pyrebase
firebase = pyrebase.initialize_app(firebase_config)
auth = firebase.auth()
storage = firebase.storage()

# -------------------------------
# ✅ Initialize Firebase Admin SDK
# -------------------------------
if not firebase_admin._apps:
    cred = credentials.Certificate(os.path.join(_app_dir(), "serviceAccountKey.json"))
    firebase_admin.initialize_app(cred, {
        "storageBucket": "records-management-faffa.firebasestorage.app"
    })

# ✅ Firestore Client
db = firestore.client()

# ✅ Admin Storage Bucket
bucket = firebase_storage.bucket()




def get_content_type(file_path):
    """Determine the correct content type for a file"""
    content_type, _ = mimetypes.guess_type(file_path)
    if not content_type:
        extension = os.path.splitext(file_path)[1].lower()
        content_type_map = {
            '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png',
            '.gif': 'image/gif', '.bmp': 'image/bmp', '.webp': 'image/webp',
            '.tiff': 'image/tiff', '.tif': 'image/tiff', '.pdf': 'application/pdf',
            '.doc': 'application/msword',
            '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            '.txt': 'text/plain', '.csv': 'text/csv'
        }
        content_type = content_type_map.get(extension, 'application/octet-stream')
    return content_type


def generate_permanent_url(storage_path):
    """Generate a permanent public URL for a file"""
    import urllib.parse
    encoded_path = urllib.parse.quote(storage_path, safe='')
    bucket_name = "records-management-faffa.firebasestorage.app"
    return f"https://storage.googleapis.com/{bucket_name}/{encoded_path}"


def upload_file_with_admin_sdk(file_path, storage_path):
    """Upload file using Admin SDK and make it permanently accessible"""
    try:
        blob = bucket.blob(storage_path)
        content_type = get_content_type(file_path)
        print(f"📋 Setting content type: {content_type} for {storage_path}")

        with open(file_path, 'rb') as file_data:
            blob.upload_from_file(file_data, content_type=content_type)

        print(f"✅ File uploaded using Admin SDK: {storage_path}")
        blob.make_public()
        print(f"✅ Made file publicly accessible")

        permanent_url = generate_permanent_url(storage_path)
        print(f"✅ Generated permanent public URL")
        return permanent_url

    except Exception as e:
        print(f"❌ Error uploading with Admin SDK: {e}")
        raise


def upload_with_pyrebase_and_make_permanent(file_path, storage_path):
    """Upload using Pyrebase then make permanent using Admin SDK"""
    try:
        print(f"📤 Uploading with Pyrebase: {storage_path}")
        storage.child(storage_path).put(file_path)
        time.sleep(2)

        blob = bucket.blob(storage_path)

        # Wait for file to be available
        max_retries = 5
        for attempt in range(max_retries):
            if blob.exists():
                break
            print(f"⏳ Waiting for file (attempt {attempt + 1}/{max_retries})")
            time.sleep(2)

        if not blob.exists():
            raise Exception("File was not uploaded successfully")

        # Fix content type
        content_type = get_content_type(file_path)
        blob.content_type = content_type
        blob.patch()
        print(f"🔧 Fixed content type to: {content_type}")

        blob.make_public()
        print(f"✅ Made file permanently accessible")

        permanent_url = generate_permanent_url(storage_path)
        return permanent_url

    except Exception as e:
        print(f"❌ Error in hybrid upload method: {e}")
        raise


def test_url_accessibility(url):
    """Test if a URL is accessible"""
    try:
        response = requests.head(url, timeout=10)
        if response.status_code == 200:
            print(f"✅ URL is accessible")
            return True
        else:
            print(f"❌ URL returned status {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Error testing URL: {e}")
        return False


# -------------------------------
# ✅ MAIN FUNCTION FOR YOUR EXISTING CODE
# -------------------------------

def get_download_url_with_fallback(storage_path):
    """
    UPDATED: Get permanent URL instead of temporary signed URLs
    This replaces the old function that was causing expiration issues
    """
    try:
        print(f"🔄 Getting permanent URL for {storage_path}")

        blob = bucket.blob(storage_path)

        # Wait for file to be available
        max_retries = 5
        for attempt in range(max_retries):
            if blob.exists():
                break
            print(f"⏳ Waiting for file (attempt {attempt + 1}/{max_retries})")
            time.sleep(2)

        if not blob.exists():
            blob.reload()
            if not blob.exists():
                raise Exception(f"File does not exist at path: {storage_path}")

        # Make it public for permanent access
        blob.make_public()
        print(f"✅ Made file permanently accessible")

        # Generate permanent URL
        permanent_url = generate_permanent_url(storage_path)
        print(f"✅ Generated permanent URL")

        return permanent_url

    except Exception as e:
        print(f"❌ Error generating permanent URL: {e}")
        raise


def upload_and_store_file(file_path, user_id, filename=None, collection_name="Uploaded_Images"):
    """Complete upload function with permanent URLs"""
    try:
        if not os.path.exists(file_path):
            raise Exception(f"File does not exist: {file_path}")

        if filename is None:
            filename = os.path.basename(file_path)

        # Generate unique storage path
        unique_id = str(uuid.uuid4())
        storage_path = f"uploads/{user_id}/{unique_id}_{filename}"

        print(f"🚀 Starting upload for: {filename}")

        # Try Admin SDK first
        try:
            permanent_url = upload_file_with_admin_sdk(file_path, storage_path)
        except Exception as admin_error:
            print(f"⚠️ Admin SDK failed: {admin_error}")
            # Fallback to Pyrebase + Admin SDK
            permanent_url = upload_with_pyrebase_and_make_permanent(file_path, storage_path)

        # Test URL
        if test_url_accessibility(permanent_url):
            # Store in Firestore
            doc_data = {
                'filename': filename,
                'storage_path': storage_path,
                'url': permanent_url,
                'user_id': user_id,
                'upload_date': datetime.datetime.now(),
                'permanent_url': True,
                'file_size': os.path.getsize(file_path),
                'content_type': get_content_type(file_path)
            }

            doc_ref = db.collection(collection_name).add(doc_data)
            print(f"✅ Stored in Firestore")

            return {
                'success': True,
                'url': permanent_url,
                'storage_path': storage_path,
                'doc_id': doc_ref[1].id,
                'filename': filename
            }
        else:
            raise Exception("Generated URL is not accessible")

    except Exception as e:
        print(f"❌ Upload failed: {e}")
        return {
            'success': False,
            'error': str(e)
        }


# -------------------------------
# ✅ MEMO BOARD (admin -> all branches)
# -------------------------------

def upload_memo(file_path, title, description, uploaded_by, admin_group=""):
    """Upload a memo file and create its Memos record. Visible to all branches."""
    try:
        if not os.path.exists(file_path):
            raise Exception(f"File does not exist: {file_path}")

        filename = os.path.basename(file_path)
        unique_id = str(uuid.uuid4())
        storage_path = f"memos/{unique_id}_{filename}"

        try:
            permanent_url = upload_file_with_admin_sdk(file_path, storage_path)
        except Exception as admin_error:
            print(f"⚠️ Admin SDK failed for memo: {admin_error}")
            permanent_url = upload_with_pyrebase_and_make_permanent(file_path, storage_path)

        doc_data = {
            'title': title.strip(),
            'description': (description or "").strip(),
            'filename': filename,
            'storage_path': storage_path,
            'url': permanent_url,
            'uploaded_by': uploaded_by,
            'admin_group': admin_group,
            # Timezone-aware UTC - a naive local datetime here gets stored as-is
            # and misread as UTC later, throwing every comparison off by the
            # server's UTC offset (broke the Memo Board's unread/read tracking).
            'uploaded_at': datetime.datetime.now(datetime.timezone.utc),
            'file_size': os.path.getsize(file_path),
            'content_type': get_content_type(file_path)
        }

        doc_ref = db.collection("Memos").add(doc_data)
        print(f"✅ Memo stored in Firestore")

        return {
            'success': True,
            'doc_id': doc_ref[1].id,
            'url': permanent_url
        }

    except Exception as e:
        print(f"❌ Memo upload failed: {e}")
        return {
            'success': False,
            'error': str(e)
        }


def delete_memo(doc_id, storage_path):
    """Delete a memo's file from Storage and its Firestore record"""
    try:
        try:
            if storage_path:
                blob = bucket.blob(storage_path)
                blob.delete()
        except Exception as e:
            print(f"⚠️ Error deleting memo file from storage: {e}")

        db.collection("Memos").document(doc_id).delete()
        return True
    except Exception as e:
        print(f"❌ Error deleting memo: {e}")
        return False


def get_all_memos():
    """Get all memos, newest first"""
    try:
        docs = db.collection("Memos").order_by(
            "uploaded_at", direction=firestore.Query.DESCENDING
        ).stream()
        memos = []
        for doc in docs:
            data = doc.to_dict()
            data['doc_id'] = doc.id
            memos.append(data)
        return memos
    except Exception as e:
        print(f"❌ Error fetching memos: {e}")
        return []


# -------------------------------
# ✅ LEGACY FUNCTIONS (for backward compatibility)
# -------------------------------

def get_proper_download_url(storage_path):
    """Legacy function - now returns permanent URL"""
    return get_download_url_with_fallback(storage_path)


def get_public_download_url(storage_path):
    """Legacy function - now returns permanent URL"""
    return get_download_url_with_fallback(storage_path)


def get_pyrebase_url_with_manual_token(storage_path):
    """Legacy function - now returns permanent URL"""
    return get_download_url_with_fallback(storage_path)


def fix_content_type_after_pyrebase_upload(storage_path, filename):
    """Fix content type after Pyrebase upload"""
    try:
        blob = bucket.blob(storage_path)
        if not blob.exists():
            print(f"⚠️ File doesn't exist: {storage_path}")
            return

        content_type = get_content_type(filename)
        blob.reload()
        if blob.content_type != content_type:
            print(f"🔧 Fixing content type: {blob.content_type} → {content_type}")
            blob.content_type = content_type
            blob.patch()
        else:
            print(f"✅ Content type already correct: {content_type}")

    except Exception as e:
        print(f"❌ Error fixing content type: {e}")


def make_all_existing_files_permanent(collection_name="Uploaded_Images"):
    """Make all existing files permanent"""
    try:
        print("🔄 Making all existing files permanent...")
        docs = db.collection(collection_name).stream()
        updated_count = 0

        for doc in docs:
            data = doc.to_dict()
            storage_path = data.get('storage_path')

            if storage_path:
                try:
                    permanent_url = get_download_url_with_fallback(storage_path)
                    if test_url_accessibility(permanent_url):
                        doc.reference.update({
                            'url': permanent_url,
                            'permanent_url': True,
                            'updated_at': datetime.datetime.now()
                        })
                        updated_count += 1
                        print(f"✅ Updated: {data.get('filename', storage_path)}")
                except Exception as e:
                    print(f"❌ Error: {e}")

        print(f"✅ Made {updated_count} files permanent")
        return updated_count

    except Exception as e:
        print(f"❌ Error: {e}")
        return 0


# =====================================
# ✅ HELPER FUNCTIONS FOR DASHBOARD
# =====================================

def update_branch_index(branch_name, corporation):
    """Update the Branches_Index collection when a new image is uploaded.
    Uses set(merge=True) rather than update() - update() raises NotFound and
    silently no-ops (caught below) for a branch's very first upload, since the
    document doesn't exist yet. That left brand-new branches permanently
    invisible in every admin dashboard until someone manually patched the
    index. set(merge=True) creates the doc on first use and merges into it
    afterwards, so it always ends up with an accurate 'corporations' array."""
    if not branch_name or not branch_name.strip():
        return

    branch_name = branch_name.strip()
    try:
        db.collection("Branches_Index").document(branch_name).set({
            "branch": branch_name,
            "last_updated": datetime.datetime.now(datetime.timezone.utc),
            "corporations": firestore.ArrayUnion([corporation]) if corporation else []
        }, merge=True)
    except Exception as e:
        print(f"[firebase_config] Error updating branch index: {e}")


def get_transaction_type_names(group=None):
    """Get ACTIVE transaction type names (for branch dropdowns).
    Pass group ('group1'/'group2'/'group3'/'global_reliance') to also respect
    per-group visibility set by Super Admin - a type hidden for that group is
    left out even if globally active."""
    try:
        types_ref = db.collection("Transaction_Types").stream()
        names = []
        for doc in types_ref:
            data = doc.to_dict() or {}
            # Types created before "active" existed have no such field - treat as active
            if not data.get("active", True) or not data.get("name"):
                continue
            if group and group in (data.get("hidden_groups") or []):
                continue
            names.append(data.get("name"))
        return names
    except Exception as e:
        print(f"[firebase_config] Error getting transaction types: {e}")
        return []


def get_transaction_types():
    """Get full Transaction_Types records (id, name, order, lotes_required, active) for Super Admin management"""
    try:
        docs = db.collection("Transaction_Types").stream()
        types = []
        for doc in docs:
            data = doc.to_dict() or {}
            data["id"] = doc.id
            types.append(data)
        types.sort(key=lambda t: (t.get("order", 9999), t.get("name", "")))
        return types
    except Exception as e:
        print(f"[firebase_config] Error getting transaction types: {e}")
        return []


def add_transaction_type(name, lotes_required, created_by):
    """Add a new transaction type. Visible in every branch's upload dropdown once active."""
    name = (name or "").strip()
    if not name:
        return False, "Transaction type name cannot be empty."
    try:
        existing = db.collection("Transaction_Types").where(
            filter=firestore.FieldFilter("name", "==", name)
        ).stream()
        if any(True for _ in existing):
            return False, f"'{name}' already exists."

        current_count = len(list(db.collection("Transaction_Types").stream()))
        db.collection("Transaction_Types").add({
            "name": name,
            "lotes_required": bool(lotes_required),
            "order": current_count + 1,
            "active": True,
            "created_at": datetime.datetime.now(datetime.timezone.utc),
            "created_by": created_by
        })
        return True, f"'{name}' added successfully."
    except Exception as e:
        print(f"[firebase_config] Error adding transaction type: {e}")
        return False, f"Failed to add transaction type: {e}"


def update_transaction_type(type_id, name=None, lotes_required=None, active=None, hidden_groups=None):
    """Partially update a transaction type by document id.
    hidden_groups: list of group keys ('group1'/'group2'/'group3'/'global_reliance')
    this type should NOT appear for, independent of the global active flag."""
    try:
        updates = {}
        if name is not None:
            name = name.strip()
            if not name:
                return False, "Transaction type name cannot be empty."
            updates["name"] = name
        if lotes_required is not None:
            updates["lotes_required"] = bool(lotes_required)
        if active is not None:
            updates["active"] = bool(active)
        if hidden_groups is not None:
            updates["hidden_groups"] = list(hidden_groups)

        if not updates:
            return False, "Nothing to update."

        db.collection("Transaction_Types").document(type_id).update(updates)
        return True, "Transaction type updated."
    except Exception as e:
        print(f"[firebase_config] Error updating transaction type: {e}")
        return False, f"Failed to update transaction type: {e}"


def unhide_all_transaction_types():
    """Clear hidden_groups on every transaction type - makes all of them
    visible to every group again, for branch upload dropdowns and admin
    filter options alike. Does not touch the separate Active/Inactive flag."""
    try:
        docs = list(db.collection("Transaction_Types").stream())
        count = 0
        for doc in docs:
            data = doc.to_dict() or {}
            if data.get("hidden_groups"):
                doc.reference.update({"hidden_groups": []})
                count += 1
        return True, f"Unhid {count} transaction type(s)."
    except Exception as e:
        print(f"[firebase_config] Error unhiding all transaction types: {e}")
        return False, f"Failed to unhide all transaction types: {e}"


def delete_transaction_type(type_id):
    """Soft-delete: deactivate a transaction type. Existing uploaded records are unaffected."""
    try:
        db.collection("Transaction_Types").document(type_id).update({"active": False})
        return True, "Transaction type deactivated."
    except Exception as e:
        print(f"[firebase_config] Error deleting transaction type: {e}")
        return False, f"Failed to delete transaction type: {e}"


# -------------------------------
# SYSTEM SETTINGS (Super Admin feature toggles, e.g. Memo Board on/off)
# -------------------------------

def get_system_setting(key, default=None):
    """Read one flag from the single System_Config/settings document."""
    try:
        doc = db.collection("System_Config").document("settings").get()
        if doc.exists:
            return (doc.to_dict() or {}).get(key, default)
        return default
    except Exception as e:
        print(f"[firebase_config] Error getting system setting '{key}': {e}")
        return default


def set_system_setting(key, value):
    """Write one flag to the single System_Config/settings document."""
    try:
        db.collection("System_Config").document("settings").set({key: value}, merge=True)
        return True, f"Setting updated."
    except Exception as e:
        print(f"[firebase_config] Error setting '{key}': {e}")
        return False, f"Failed to update setting: {e}"


# -------------------------------
# HEAD OFFICE DEPARTMENT VISIBILITY (Super Admin feature)
# -------------------------------

def _dept_doc_id(department):
    """Firestore's .document() path parser splits on '/', and department names
    like 'Cash Management A/P Department' contain one - sanitize before using
    a department name as a document id (applies to every Head_Office_Config
    read/write, not just the ones added here)."""
    return (department or "").replace("/", "-")


def get_all_departments_with_status():
    """Every Head Office department (from corporations.DEPARTMENT_CONFIG) with its
    hidden status, for Super Admin's department visibility management."""
    try:
        from corporations import DEPARTMENT_CONFIG
        departments = []
        for dept in DEPARTMENT_CONFIG.keys():
            doc = db.collection("Head_Office_Config").document(_dept_doc_id(dept)).get()
            hidden = (doc.to_dict() or {}).get("hidden", False) if doc.exists else False
            departments.append({"department": dept, "hidden": hidden})
        return departments
    except Exception as e:
        print(f"[firebase_config] Error getting departments: {e}")
        return []


def set_department_hidden(department, hidden):
    """Hide or unhide a Head Office department across the Head Office dashboard."""
    try:
        db.collection("Head_Office_Config").document(_dept_doc_id(department)).set(
            {"hidden": bool(hidden)}, merge=True
        )
        return True, f"'{department}' is now {'hidden' if hidden else 'visible'}."
    except Exception as e:
        print(f"[firebase_config] Error setting department hidden status: {e}")
        return False, f"Failed to update '{department}': {e}"


def get_hidden_departments():
    """Set of department names currently hidden - for filtering Head Office UI."""
    try:
        return {d["department"] for d in get_all_departments_with_status() if d.get("hidden")}
    except Exception as e:
        print(f"[firebase_config] Error getting hidden departments: {e}")
        return set()


def is_lotes_required(transaction_type):
    """Check if a transaction type requires LOTES field"""
    try:
        docs = db.collection("Transaction_Types").where(
            filter=firestore.FieldFilter("name", "==", transaction_type)
        ).stream()
        for doc in docs:
            # DocumentSnapshot.get() no longer takes a default value argument -
            # go through to_dict() instead, which is always safe against a missing field.
            return (doc.to_dict() or {}).get("lotes_required", False)
        return False
    except Exception as e:
        print(f"[firebase_config] Error checking LOTES requirement: {e}")
        return False


def decrement_branch_index(branch_name, corporation):
    """Decrement branch count when image is deleted"""
    if not branch_name or not branch_name.strip():
        return

    branch_name = branch_name.strip()
    try:
        db.collection("Branches_Index").document(branch_name).set({
            "branch": branch_name,
            "last_updated": datetime.datetime.now(datetime.timezone.utc)
        }, merge=True)
    except Exception as e:
        print(f"[firebase_config] Error decrementing branch index: {e}")


def _branch_hidden_for_group(data, group):
    """True if a Branches_Index doc's data means this branch should be hidden
    for the given group key ('group1'/'group2'/'group3'/'global_reliance').
    Checks both the legacy global 'hidden' flag (hides everywhere - kept for
    branches toggled before per-group hiding existed) and the newer
    'hidden_groups' list (hides from specific groups only, e.g. a Group 1
    branch that Global Reliance's admin view shouldn't see, while Group 1
    itself still can)."""
    if data.get("hidden", False):
        return True
    if group and group in (data.get("hidden_groups") or []):
        return True
    return False


def get_branches_from_index(corporations, group=None):
    """Get all VISIBLE branches for given corporations from Branches_Index.
    Pass group ('group1'/'group2'/'group3'/'global_reliance') to also respect
    per-group hiding - a branch hidden only for that group is excluded even
    if it's visible to every other group."""
    try:
        branches = []
        docs = db.collection("Branches_Index").stream()
        for doc in docs:
            data = doc.to_dict()
            if not data or "corporations" not in data:
                continue
            if _branch_hidden_for_group(data, group):
                continue
            # Check if any corporation in the list is in the document's corporations
            if any(corp in data.get("corporations", []) for corp in corporations):
                branches.append(doc.id)
        return sorted(branches)
    except Exception as e:
        print(f"[firebase_config] Error getting branches from index: {e}")
        return []


def get_all_branches_with_status():
    """Get every branch in Branches_Index with its corporations, legacy hidden
    flag, and per-group hidden_groups list, for Super Admin's branch
    visibility management."""
    try:
        branches = []
        docs = db.collection("Branches_Index").stream()
        for doc in docs:
            data = doc.to_dict() or {}
            branches.append({
                "branch": doc.id,
                "corporations": data.get("corporations", []),
                "hidden": data.get("hidden", False),
                "hidden_groups": data.get("hidden_groups", [])
            })
        branches.sort(key=lambda b: b["branch"])
        return branches
    except Exception as e:
        print(f"[firebase_config] Error getting all branches: {e}")
        return []


def set_branch_hidden(branch_name, hidden):
    """Legacy: hide or unhide a branch across every admin dashboard at once.
    Kept for callers that only need on/off; prefer set_branch_hidden_groups
    for per-group control."""
    try:
        db.collection("Branches_Index").document(branch_name).set(
            {"hidden": bool(hidden)}, merge=True
        )
        return True, f"'{branch_name}' is now {'hidden' if hidden else 'visible'}."
    except Exception as e:
        print(f"[firebase_config] Error setting branch hidden status: {e}")
        return False, f"Failed to update '{branch_name}': {e}"


def set_branch_hidden_groups(branch_name, hidden_groups):
    """Set exactly which groups a branch is hidden from. Also clears the
    legacy global 'hidden' flag, since this call is the Super Admin explicitly
    taking per-group control of this branch's visibility."""
    try:
        db.collection("Branches_Index").document(branch_name).set({
            "hidden_groups": list(hidden_groups),
            "hidden": False
        }, merge=True)
        return True, f"Updated visibility for '{branch_name}'."
    except Exception as e:
        print(f"[firebase_config] Error setting branch hidden_groups: {e}")
        return False, f"Failed to update '{branch_name}': {e}"


def unhide_all_branches():
    """Clear every hide flag (legacy global + per-group) on every branch."""
    try:
        docs = list(db.collection("Branches_Index").stream())
        count = 0
        for doc in docs:
            data = doc.to_dict() or {}
            if data.get("hidden") or data.get("hidden_groups"):
                doc.reference.set({"hidden": False, "hidden_groups": []}, merge=True)
                count += 1
        return True, f"Unhid {count} branch(es)."
    except Exception as e:
        print(f"[firebase_config] Error unhiding all branches: {e}")
        return False, f"Failed to unhide all branches: {e}"


def update_head_office_index(department, transaction_type):
    """Update Head Office index for fast lookups (TEMPORARY: audit period)"""
    try:
        # Create or update index entry
        index_ref = db.collection("Head_Office_Index").document(f"{department}_{transaction_type}")
        index_ref.set({
            "department": department,
            "transaction_type": transaction_type,
            "last_updated": datetime.datetime.now()
        }, merge=True)
        print(f"[firebase_config] Updated Head Office index for {department} - {transaction_type}")
    except Exception as e:
        print(f"[firebase_config] Error updating Head Office index: {e}")


def get_head_office_custom_transactions(department):
    """Get custom transactions for a department from Firebase"""
    try:
        doc = db.collection("Head_Office_Config").document(_dept_doc_id(department)).get()
        if doc.exists:
            data = doc.to_dict()
            return data.get("custom_transactions", [])
        return []
    except Exception as e:
        print(f"[firebase_config] Error getting custom transactions for {department}: {e}")
        return []


def add_head_office_custom_transaction(department, name, added_by=""):
    """Add a custom transaction type to a Head Office department."""
    name = (name or "").strip()
    if not name:
        return False, "Transaction type name cannot be empty."
    try:
        existing = get_head_office_custom_transactions(department)
        if name in existing:
            return False, f"'{name}' already exists for {department}."

        from corporations import DEPARTMENT_CONFIG
        built_in = DEPARTMENT_CONFIG.get(department, {}).get("transactions", [])
        if name in built_in:
            return False, f"'{name}' is already a built-in type for {department}."

        db.collection("Head_Office_Config").document(_dept_doc_id(department)).set({
            "custom_transactions": firestore.ArrayUnion([name]),
            "last_updated": datetime.datetime.now(datetime.timezone.utc),
            "last_updated_by": added_by
        }, merge=True)
        return True, f"'{name}' added to {department}."
    except Exception as e:
        print(f"[firebase_config] Error adding custom transaction: {e}")
        return False, f"Failed to add transaction type: {e}"


def delete_head_office_custom_transaction(department, name):
    """Remove a custom transaction type from a Head Office department."""
    try:
        db.collection("Head_Office_Config").document(_dept_doc_id(department)).set({
            "custom_transactions": firestore.ArrayRemove([name])
        }, merge=True)
        return True, f"'{name}' removed from {department}."
    except Exception as e:
        print(f"[firebase_config] Error deleting custom transaction: {e}")
        return False, f"Failed to delete transaction type: {e}"
