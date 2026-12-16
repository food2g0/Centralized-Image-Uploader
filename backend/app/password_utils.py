"""
Password hashing/verification shared by every login path. Replaces the old
`.where("password", "==", password)` plaintext comparison that lived in
auth.py - and that the Tkinter desktop app's login_gui.py does too, against
the exact same Firestore collections (Admin, Users_db, Head_Office_USR).

No bulk migration script: existing records already hold plaintext passwords,
so verify_password() accepts BOTH a bcrypt hash (new accounts, and anything
rehashed) and legacy plaintext (everything created before this fix) - a
successful legacy-plaintext match should be followed by rewriting that
record's password to a hash (see callers), so accounts upgrade themselves
the first time their owner logs in anywhere, instead of a risky one-shot
rewrite of every credential in the database at once.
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
