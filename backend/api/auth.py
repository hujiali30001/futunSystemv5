"""
认证 API 端点

提供登录、登出、Token 刷新和当前用户信息查询接口。
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.deps import create_access_token, get_current_user
from backend.services.auth_service import authenticate_user
from backend.models.user import User

router = APIRouter()


class LoginRequest(BaseModel):
    """登录请求体"""
    username: str
    password: str


class TokenResponse(BaseModel):
    """Token 响应体"""
    access_token: str
    token_type: str = "bearer"


class UserInfoResponse(BaseModel):
    """用户信息响应体"""
    id: int
    username: str
    nickname: str
    role: str
    status: str

    class Config:
        from_attributes = True  # 允许从 ORM 对象直接转换


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    """
    用户登录接口。

    验证用户名和密码，返回 JWT 访问令牌。

    异常:
        HTTPException 401: 用户名或密码错误
        HTTPException 403: 账户已被禁用
    """
    # 验证用户名和密码
    user = await authenticate_user(db, req.username, req.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")

    # 检查账户状态
    if user.status.value == "disabled":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账户已被禁用，请联系管理员")

    # 创建 JWT Token
    token = create_access_token(user.id, user.username, user.role.value)
    return TokenResponse(access_token=token)


@router.get("/user-info", response_model=UserInfoResponse)
async def user_info(current_user: User = Depends(get_current_user)):
    """
    获取当前登录用户信息。

    需要有效的 Token（自动从请求头提取）。
    """
    return current_user


@router.post("/logout")
async def logout():
    """
    用户登出。

    由于 JWT 是无状态的，服务端不需要做额外操作。
    客户端应丢弃本地存储的 Token。
    """
    return {"message": "已登出"}


@router.post("/refresh-token", response_model=TokenResponse)
async def refresh_token(current_user: User = Depends(get_current_user)):
    """
    刷新 JWT Token。

    使用当前有效 Token 签发新的 Token，延长登录有效期。
    """
    token = create_access_token(current_user.id, current_user.username, current_user.role.value)
    return TokenResponse(access_token=token)
