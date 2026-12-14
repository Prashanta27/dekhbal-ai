"""Dekhbal.ai — Database Connection & Async Session Manager

Plan Part 8: Database Engine & Session Management
সাপোর্ট: PostgreSQL (asyncpg) ও SQLite (aiosqlite)
"""

from __future__ import annotations

from typing import AsyncGenerator
from loguru import logger
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from campusshield.config.settings import settings
from campusshield.database.models import Base


def create_engine_instance(url: str | None = None) -> AsyncEngine:
    """ডাটাবেজ ইঞ্জিন তৈরি করো"""
    db_url = url or settings.db.url
    is_sqlite = db_url.startswith("sqlite")

    engine_kwargs: dict = {
        "echo": settings.db.echo,
        "future": True,
    }

    if is_sqlite:
        engine_kwargs["connect_args"] = {"check_same_thread": False}
    else:
        # PostgreSQL specific pool options
        engine_kwargs["pool_size"] = settings.db.pool_size
        engine_kwargs["max_overflow"] = settings.db.max_overflow

    logger.info(f"Database Engine তৈরি হচ্ছে: {db_url.split('@')[-1] if '@' in db_url else db_url}")
    return create_async_engine(db_url, **engine_kwargs)


# গ্লোবাল ইঞ্জিন ও সেশন মেকার
engine: AsyncEngine = create_engine_instance()
async_session_maker = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """ডাটাবেজের সব টেবিল স্বয়ংক্রিয়ভাবে তৈরি করো (যদি আগে তৈরি না থাকে)"""
    eng = target_engine or engine
    logger.info("Database টেবিল সিনক্রোনাইজেশন শুরু...")
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database টেবিল তৈরি/ভেরিফিকেশন সম্পন্ন ✅")


async def drop_db(target_engine: AsyncEngine | None = None) -> None:
    """টেস্টিং বা রিসেটের জন্য সব টেবিল ড্রপ করো"""
    eng = target_engine or engine
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    logger.warning("Database সব টেবিল মুছে ফেলা হয়েছে")


async def close_db(target_engine: AsyncEngine | None = None) -> None:
    """ইঞ্জিন কানেকশন ডিসপোজ করো"""
    eng = target_engine or engine
    await eng.dispose()
    logger.info("Database কানেকশন বন্ধ করা হয়েছে")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI ডিপেন্ডেন্সি ইনজেকশনের জন্য সেশন জেনারেটর"""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
