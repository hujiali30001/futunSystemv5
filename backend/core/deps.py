"""
安全依赖注入模块

提供 JWT Token 的创建、验证和用户认证相关的 FastAPI 依赖函数。
"""

from datetime import datetime, timedelta
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.config import get_settings
from backend.core.database import get_db
from backend.models.user import User, UserStatus

settings = get_settings()

# HTTP Bearer Token 认证方案：从请求头 Authorization: Bearer <token> 中提取
security = HTTPBearer()


def create_access_token(user_id: int, username: str, role: str) -> str:
    """
    创建 JWT 访问令牌。

    参数:
        user_id: int - 用户 ID
        username: str - 用户名
        role: str - 用户角色

    返回:
        str - HS256 签名的 JWT Token，有效期由 JWT_EXPIRE_MINUTES 决定
    """
    payload = {
        "sub": str(user_id),           # subject：用户唯一标识
        "username": username,          # 用户名
        "role": role,                  # 角色
        "iat": datetime.utcnow(),      # 签发时间
        "exp": datetime.utcnow() + timedelta(minutes=settings.JWT_EXPIRE_MINUTES),  # 过期时间
    }
    # 使用 HS256 算法签名
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """
    解码并验证 JWT Token。

    参数:
        token: str - JWT Token 字符串

    返回:
        dict - 解码后的载荷数据

    异常:
        HTTPException 401: Token 无效或已过期
    """
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token 无效或已过期，请重新登录")


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    从请求中提取当前登录用户（FastAPI 依赖注入）。

    验证 Token 有效性和用户存在性，检查账户状态。
    在所有需要认证的接口中使用此依赖。

    异常:
        HTTPException 401: Token 无效或用户不存在
        HTTPException 403: 账户已被禁用
    """
    # 解码 Token 获取载荷
    payload = decode_access_token(credentials.credentials)

    # 从载荷中提取用户 ID
    user_id = int(payload.get("sub", 0))
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token 载荷无效")

    # 查询数据库获取用户对象
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在")

    # 检查账户是否被禁用
    if user.status == UserStatus.DISABLED:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账户已被禁用，请联系管理员")

    return user


async def get_current_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    验证当前用户具有管理员权限。

    用于管理端接口的权限守卫。
    """
    if current_user.role.value not in ("admin", "super_admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")
    return current_user
