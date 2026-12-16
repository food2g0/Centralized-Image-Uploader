"""
Password hashing/verification shared by every login and account-creation
screen in this app. Replaces the old `.where("password", "==", password)`
plaintext comparison - and the FastAPI backend's own auth.py does the exact
same thing via backend/app/password_utils.py, against the SAME Firestore
collections (Admin, Users_db, Head_Office_USR).

No bulk migration script: existing records already hold plaintext passwords,
so verify_password() accepts BOTH a bcrypt hash (new accounts, and anything
rehashed) and legacy plaintext (everything created before this fix) - a
successful legacy-plaintext match should be followed by rewriting that
record's password to a hash (see login_gui.py), so accounts upgrade
themselves the first time their owner logs in anywhere (this app or the web
app), instead of a risky one-shot rewrite of every credential at once.
"""
import bcrypt

_BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def is_hashed(stored: str) -> bool:
    return bool(stored) and stored.startswith(_BCRYPT_PREFIXES)


def verify_password(stored: str, provided: str) -> bool:
    """True if `provided` matches `stored`, whichever format `stored` is in."""
    if not stored:
        return False
    if is_hashed(stored):
        try:
            return bcrypt.checkpw(provided.encode("utf-8"), stored.encode("utf-8"))
        except ValueError:
            return False
    return stored == provided
