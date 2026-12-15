import asyncio
import sys

from sqlalchemy import select

from app.database import AsyncSessionLocal, init_db
from app.models import User, UserRole
from app.security import hash_password


async def create_admin(email: str, password: str, full_name: str) -> None:
    await init_db()
    async with AsyncSessionLocal() as db:
        existing = await db.scalar(select(User).where(User.email == email))
        if existing:
            existing.role = UserRole.admin
            print(f"Existing user {email} promoted to admin.")
        else:
            db.add(User(
                email=email,
                hashed_password=hash_password(password),
                full_name=full_name,
                role=UserRole.admin,
            ))
            print(f"Admin user {email} created.")
        await db.commit()


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print('Usage: python -m scripts.create_admin <email> <password> "<full name>"')
        sys.exit(1)
    asyncio.run(create_admin(sys.argv[1], sys.argv[2], sys.argv[3]))
