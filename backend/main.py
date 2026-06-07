"""
福润超级套利系统 - FastAPI 应用入口

负责：初始化 FastAPI 应用、注册中间件、路由和生命周期管理。
"""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings

settings = get_settings()

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')
logger = logging.getLogger('furun')


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI 应用生命周期管理器"""
    logger.info(f"启动: {settings.APP_NAME} v{settings.APP_VERSION}")
    yield
    logger.info(f"已停止: {settings.APP_NAME}")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="福润超级套利系统 - 加密货币跨交易所套利平台",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS 跨域中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 路由
from backend.api import api_router
app.include_router(api_router)

# WebSocket 路由（无前缀）
from backend.api.ws import router as ws_router
app.include_router(ws_router)


# 健康检查端点
@app.get("/health", tags=["系统"])
async def health():
    """综合健康检查"""
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/health/live", tags=["系统"])
async def liveness():
    """进程存活检查"""
    return {"status": "alive"}


@app.get("/health/ready", tags=["系统"])
async def readiness():
    """就绪检查"""
    return {"status": "ready"}
