"""Provision a teacher from the server terminal: python -m db.teacher_account "Dr Rivera"."""
import argparse
import hashlib
import secrets

from dotenv import load_dotenv
from db import store


def provision(name: str) -> str:
    key = secrets.token_urlsafe(32)
    store.add_teacher(name, hashlib.sha256(key.encode()).hexdigest(), secrets.token_hex(5).upper())
    return key


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    args = parser.parse_args()
    if not 1 <= len(args.name.strip()) <= 100:
        parser.error("Enter a teacher name of 1 to 100 characters.")
    load_dotenv()
    store.init_db()
    print("Private teacher sign-in key (shown once):", provision(args.name.strip()))
