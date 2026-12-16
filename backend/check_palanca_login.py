"""
One-off, read-only script: prints the stored username/password for the
Palanca branch account (Users_db), so you can compare against what's
actually being typed at login. Run from the backend/ directory with the
project's venv:

    .venv\\Scripts\\python.exe check_palanca_login.py

Safe to delete after use.
"""
import firebase_admin
from firebase_admin import credentials, firestore

cred = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(cred)
db = firestore.client()

DOC_ID = "1ID7ZNVEwzr0JuMZMt88"  # Users_db/Palanca (usr-00144)

ref = db.collection("Users_db").document(DOC_ID)
data = ref.get().to_dict() or {}

print("username:   ", repr(data.get("username")))
print("password:   ", repr(data.get("password")))
print("branch:     ", repr(data.get("branch")))
print("corporations:", repr(data.get("corporations")))
print("disabled:   ", repr(data.get("disabled")))
