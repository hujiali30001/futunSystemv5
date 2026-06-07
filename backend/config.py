"""
乾坤超级套利系统 - 全局配置模块

集中管理所有环境变量和系统配置参数。
所有敏感信息从环境变量读取，不硬编码到代码中。
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """应用配置类，自动从 .env 文件和系统环境变量加载配置"""

    model_config = {"extra": "ignore", "env_file": ".env", "env_file_encoding": "utf-8"}

    # ===== 应用基础配置 =====
    APP_NAME: str = "FuRun"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"

    # ===== 数据库配置 =====
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "furun"
    POSTGRES_USER: str = "furun"
    POSTGRES_PASSWORD: str = "furun"

    @property
    def DATABASE_URL(self) -> str:
        """构建异步数据库连接 URL（使用 asyncpg 驱动）"""
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def DATABASE_URL_SYNC(self) -> str:
        """构建同步数据库连接 URL（Alembic 数据库迁移使用）"""
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    # ===== Redis 配置 =====
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0

    @property
    def REDIS_URL(self) -> str:
        """构建 Redis 连接 URL"""
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    @property
    def CELERY_BROKER_URL(self) -> str:
        """Celery 消息代理 URL（使用 Redis 1 号数据库）"""
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/1"

    @property
    def CELERY_RESULT_BACKEND(self) -> str:
        """Celery 结果存储后端 URL（使用 Redis 2 号数据库）"""
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/2"

    # ===== JWT 认证配置 =====
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440  # Token 过期时间（分钟），24小时

    # ===== AES 加密配置（API 密钥存储用）=====
    AES_ENCRYPTION_KEY: str = "0123456789abcdef0123456789abcdef"

    # ===== 风控全局默认参数 =====
    GLOBAL_MAX_LEVERAGE: int = 125      # 全局最大杠杆倍数
    GLOBAL_MAX_POSITION_USDT: int = 1000000  # 全局最大持仓金额（USDT）
    GLOBAL_MAX_SIMULATION_RULES: int = 10    # 单用户最大模拟规则数

    # ===== CORS 跨域配置 =====
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]


@lru_cache()
def get_settings() -> Settings:
    """
    获取应用配置单例。

    使用 lru_cache 确保进程生命周期内只创建一次实例，
    避免重复读取环境变量和解析 .env 文件。
    """
    return Settings()
