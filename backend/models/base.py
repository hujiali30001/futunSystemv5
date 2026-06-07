"""
数据库基础模型模块

所有 ORM 模型继承此基类，统一获得：
- 自增主键 id（BIGINT 类型）
- 创建时间 created_at（插入时自动填充 UTC）
- 更新时间 updated_at（每次更新自动刷新 UTC）
"""

from datetime import datetime
from sqlalchemy import BigInteger, Integer, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 声明式基类，所有 ORM 模型的父类"""
    pass


class TimestampMixin:
    """时间戳混入类（Mixin），为模型自动添加创建和更新时间"""

    # 创建时间：插入时由数据库服务器自动设置为当前 UTC 时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False,
        comment="创建时间（UTC）"
    )

    # 更新时间：每次 UPDATE 时数据库服务器自动刷新为当前 UTC 时间
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(),
        onupdate=func.now(), nullable=False,
        comment="更新时间（UTC）"
    )
