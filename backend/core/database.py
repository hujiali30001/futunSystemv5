"""
数据库核心模块

管理 SQLAlchemy 异步引擎（AsyncEngine）和会话工厂。
使用 PostgreSQL + asyncpg 驱动。引擎采用懒加载模式。
"""

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from backend.config import get_settings

settings = get_settings()

_engine = None
_session_factory = None


def get_engine():
    """获取或创建异步 PostgreSQL 数据库引擎（懒加载，首次调用时创建）"""
    global _engine
    if _engine is None:
        _engine = create_async_engine(
            settings.DATABASE_URL,
            pool_size=20,       # 连接池常驻连接数
            max_overflow=10,    # 允许超出的临时连接数
            pool_pre_ping=True, # 取连接前先 ping 测试连通性
            echo=settings.DEBUG,
        )
    return _engine


def get_session_factory():
    """获取或创建异步会话工厂（懒加载）"""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            get_engine(), class_=AsyncSession, expire_on_commit=False,
        )
    return _session_factory


async def get_db() -> AsyncSession:
    """
    FastAPI 依赖注入：获取数据库会话。

    请求开始时创建会话，结束时自动关闭。
    成功时自动提交，异常时自动回滚。
    """
    async with get_session_factory()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
