"""
通用配置 API 端点 - API 密钥管理和系统全局配置。
"""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.core.database import get_db
from backend.core.deps import get_current_user
from backend.models.user import User
from backend.models.api_key import ApiKey
router = APIRouter()

class ApiKeyCreate(BaseModel):
    exchange: str; label: str = ""; api_key: str; secret_key: str; passphrase: str = ""; permissions: str = "trade"

@router.get("/api-keys", tags=["配置"])
async def list_api_keys(db=Depends(get_db), user=Depends(get_current_user)):
    """获取当前用户的所有 API 密钥"""
    result = await db.execute(select(ApiKey).where(ApiKey.user_id == user.id))
    return result.scalars().all()

@router.post("/api-keys", tags=["配置"])
async def create_api_key(req: ApiKeyCreate, db=Depends(get_db), user=Depends(get_current_user)):
    """添加一个新的 API 密钥"""
    key = ApiKey(user_id=user.id, exchange=req.exchange, label=req.label or req.exchange, api_key=req.api_key, permissions=req.permissions)
    db.add(key); await db.commit()
    return {"code":0,"msg":"API 密钥添加成功"}

@router.delete("/api-keys/{key_id}", tags=["配置"])
async def delete_api_key(key_id: int, db=Depends(get_db), user=Depends(get_current_user)):
    result = await db.execute(select(ApiKey).where(ApiKey.id==key_id, ApiKey.user_id==user.id))
    if not result.scalar_one_or_none(): raise HTTPException(404, "API 密钥不存在")
    await db.delete(result.scalar_one_or_none()); await db.commit()
    return {"code":0,"msg":"API 密钥已删除"}

@router.get("/global", tags=["配置"])
async def global_config(user=Depends(get_current_user)):
    from backend.config import get_settings; s=get_settings()
    return {"code":0,"data":{"global_max_leverage":s.GLOBAL_MAX_LEVERAGE,"global_max_position_usdt":s.GLOBAL_MAX_POSITION_USDT,"global_max_simulation_rules":s.GLOBAL_MAX_SIMULATION_RULES}}
