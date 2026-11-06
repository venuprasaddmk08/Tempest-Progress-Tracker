"""
app/scripts/create_initial_user.py
──────────────────────────────────
CLI utility to safely bootstrap the initial teacher or administrator account
without hardcoding or shipping default credentials.

Usage:
  python -m app.scripts.create_initial_user \
      --email teacher@example.com \
      --name "Prof. Ada Lovelace" \
      --department "Computer Science" \
      --role teacher

If password is not provided via --password, it will be prompted securely
using getpass so it is never stored in shell history.
"""
from __future__ import annotations

import argparse
import asyncio
import getpass
import sys

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import hash_password, validate_password_policy
from app.models.enums import UserRole
from app.models.user import TeacherProfile, User
from app.services.id_gen import generate_teacher_public_id


async def create_user(email: str, name: str, department: str, role_str: str, password: str) -> None:
    role = UserRole(role_str)
    if role != UserRole.teacher:
        print(f"[ERROR] Currently only 'teacher' role can be bootstrapped via CLI. Got: {role_str}")
        sys.exit(1)

    pwd_err = validate_password_policy(password)
    if pwd_err:
        print(f"[ERROR] Password policy validation failed: {pwd_err}")
        sys.exit(1)

    async with AsyncSessionLocal() as db:
        # Check if user already exists
        existing = await db.scalar(select(User).where(User.email == email))
        if existing:
            print(f"[ERROR] User with email {email} already exists (ID: {existing.id}).")
            sys.exit(1)

        user = User(
            email=email,
            hashed_password=hash_password(password),
            role=role,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        await db.flush()

        public_id = await generate_teacher_public_id(db)
        profile = TeacherProfile(
            user_id=user.id,
            public_id=public_id,
            full_name=name,
            department=department,
        )
        db.add(profile)
        await db.commit()

        print(f"[SUCCESS] Created {role.value} account successfully!")
        print(f"  Email:      {email}")
        print(f"  Public ID:  {public_id}")
        print(f"  Full Name:  {name}")
        print(f"  Department: {department}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap initial teacher/admin account.")
    parser.add_argument("--email", required=True, help="User email address")
    parser.add_argument("--name", required=True, help="Full display name")
    parser.add_argument("--department", default="Administration", help="Department")
    parser.add_argument("--role", default="teacher", choices=["teacher"], help="Account role")
    parser.add_argument("--password", help="Plaintext password (prompted if omitted)")

    args = parser.parse_args()

    password = args.password
    if not password:
        password = getpass.getpass("Enter password (min 8 chars, 1 letter, 1 digit): ")
        password_confirm = getpass.getpass("Confirm password: ")
        if password != password_confirm:
            print("[ERROR] Passwords do not match.")
            sys.exit(1)

    asyncio.run(
        create_user(
            email=args.email.strip().lower(),
            name=args.name.strip(),
            department=args.department.strip(),
            role_str=args.role,
            password=password,
        )
    )


if __name__ == "__main__":
    main()
