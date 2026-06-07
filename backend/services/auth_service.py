"""
认证业务逻辑模块 - 处理用户登录验证和用户创建。
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.models.user import User

async def authenticate_user(db: AsyncSession, username: str, password: str) -> User | None:
    """验证用户名和密码。成功返回用户对象，失败返回 None"""
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if not user or not user.verify_password(password):
        return None
    return user

async def create_user(db: AsyncSession, username: str, password: str, nickname: str = "", role: str = "trader") -> User:
    """创建新用户并保存到数据库，密码自动哈希存储"""
    from backend.models.user import UserRole
    user = User(username=username, nickname=nickname or username, role=UserRole(role))
    user.set_password(password)
    db.add(user); await db.flush()
    return user
