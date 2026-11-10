"""
backend/reset_db.py
───────────────────
Script to reset the database by dropping all tables and recreating the schema.
Works for both local SQLite development and production PostgreSQL (Neon).

Usage:
    cd backend
    python reset_db.py
"""
import asyncio
import os
import sys

# Ensure backend directory is in python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.config import settings
from app.core.database import Base, engine
import app.models  # noqa: F401 - registers all ORM models


async def reset_database():
    url = settings.DATABASE_URL
    print(f"[*] Target Database: {url.split('@')[-1] if '@' in url else url}")
    print(f"[*] Environment: {settings.APP_ENV}")

    # For local SQLite, we can also remove the file directly if preferred
    if url.startswith("sqlite"):
        db_path = url.replace("sqlite+aiosqlite:///", "").replace("sqlite:///", "")
        if os.path.exists(db_path):
            print(f"[*] Dropping SQLite file: {db_path}")
            try:
                os.remove(db_path)
                print("[+] Local SQLite database file removed successfully.")
            except Exception as e:
                print(f"[!] Warning removing file directly: {e}")

    print("[*] Connecting and recreating schema...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        print("[+] Dropped all existing tables.")
        await conn.run_sync(Base.metadata.create_all)
        print("[+] Recreated all tables successfully according to current models.")

    print("\n✅ Database reset complete! All tables are fresh and empty.")


if __name__ == "__main__":
    confirm = input("⚠️  Are you sure you want to completely RESET the database? All data will be lost. (y/N): ")
    if confirm.strip().lower() in ("y", "yes"):
        asyncio.run(reset_database())
    else:
        print("[-] Operation cancelled.")
