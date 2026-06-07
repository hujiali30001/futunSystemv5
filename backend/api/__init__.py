"""
API 路由注册中心 - 汇集所有子路由并统一挂载到 /api/v1 前缀。
"""
from fastapi import APIRouter
from .auth import router as auth_router
from .market import router as market_router
from .config_api import router as config_router
from .rules import router as rules_router
from .reports import router as reports_router
from .ws import router as ws_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router, prefix="/auth", tags=["认证"])
api_router.include_router(market_router, prefix="/market", tags=["行情"])
api_router.include_router(config_router, prefix="/config", tags=["配置"])
api_router.include_router(rules_router, tags=["规则"])
api_router.include_router(reports_router, prefix="/reports", tags=["报表"])
