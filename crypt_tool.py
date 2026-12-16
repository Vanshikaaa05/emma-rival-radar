"""Encryption helpers. AES-256-GCM, key from the team password via PBKDF2-SHA256.
Blob layout: salt(16) | iv(12) | ciphertext+tag.

  python crypt_tool.py pack     data/snapshots + bundles  -> data/history.enc
  python crypt_tool.py unpack   data/history.enc          -> data/snapshots + bundles
The password comes from the SITE_PASSWORD environment variable (a GitHub secret in the cloud).
"""
import os, sys, io, tarfile, glob
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

R = os.path.dirname(os.path.abspath(__file__))
ITER = 200_000


def password():
    p = os.environ.get("SITE_PASSWORD", "")
    if len(p) < 12:
        sys.exit("SITE_PASSWORD is missing or shorter than 12 characters. Add it under Settings > Secrets and variables > Actions.")
    return p


def derive(pw, salt):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(pw.encode())


def encrypt(pw, data, salt=None):
    salt = salt or os.urandom(16)
    iv = os.urandom(12)
    return salt + iv + AESGCM(derive(pw, salt)).encrypt(iv, data, None)


def decrypt(pw, blob):
    salt, iv, ct = blob[:16], blob[16:28], blob[28:]
    return AESGCM(derive(pw, salt)).decrypt(iv, ct, None)


def pack():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        if os.path.isdir(os.path.join(R, "data", "snapshots")):
            t.add(os.path.join(R, "data", "snapshots"), arcname="snapshots")
        for f in glob.glob(os.path.join(R, "data", "bundle-*.json")):
            t.add(f, arcname=os.path.basename(f))
    open(os.path.join(R, "data", "history.enc"), "wb").write(encrypt(password(), buf.getvalue()))
    print("history saved (encrypted)")


def unpack():
    f = os.path.join(R, "data", "history.enc")
    if not os.path.exists(f):
        print("no history yet (first run)"); return
    try:
        raw = decrypt(password(), open(f, "rb").read())
    except Exception:
        sys.exit("Could not unlock data/history.enc. SITE_PASSWORD differs from the one used before. Use the old password, or delete data/history.enc to start a fresh history.")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as t:
        t.extractall(os.path.join(R, "data"), filter="data")
    print("history unlocked")


if __name__ == "__main__":
    {"pack": pack, "unpack": unpack}[sys.argv[1]]()
