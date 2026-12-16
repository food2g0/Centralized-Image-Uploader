"""
One-off script: resets the 'superadmin' Head_Office_USR account's password
to a new, randomly-generated value, hashed the same way the app does for
any other account (app.password_utils.hash_password). Prints the new
plaintext password once so it can be used to log in - run this from the
backend/ directory with the project's venv:

    .venv\\Scripts\\python.exe reset_superadmin_password.py

Safe to delete after use.
"""
import secrets
import string

import firebase_admin
from firebase_admin import credentials, firestore

from app.password_utils import hash_password

cred = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(cred)
db = firestore.client()

DOC_ID = "E8FPLdB9olI503ZuAEQi"  # Head_Office_USR/superadmin

alphabet = string.ascii_letters + string.digits
new_password = "".join(secrets.choice(alphabet) for _ in range(14))

ref = db.collection("Head_Office_USR").document(DOC_ID)
snap = ref.get()
if not snap.exists:
    raise SystemExit(f"Document {DOC_ID} not found - nothing was changed.")

ref.update({"password": hash_password(new_password)})

print("Password reset successfully for username: superadmin")
print(f"New password: {new_password}")
