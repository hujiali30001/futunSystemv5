"""
Database initialization script: creates all tables and seeds default admin user.
Run: python scripts/init_db.py
"""
import asyncio
import sys
sys.path.insert(0, '.')

from sqlalchemy import text
from backend.models.base import Base
from backend.models.user import User, UserRole
from backend.core.database import engine, AsyncSessionLocal


async def init_db():
    """Create all tables and seed super admin user."""
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("Tables created.")

    # Seed admin user
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            text("SELECT id FROM users WHERE username = 'admin'")
        )
        if result.scalar_one_or_none() is None:
            admin = User(
                username="admin",
                nickname="Administrator",
                role=UserRole.SUPER_ADMIN,
            )
            admin.set_password("admin123")
            session.add(admin)
            await session.commit()
            print("Admin user created (admin / admin123)")
        else:
            print("Admin user already exists.")

    await engine.dispose()
    print("Done.")


if __name__ == "__main__":
    asyncio.run(init_db())
