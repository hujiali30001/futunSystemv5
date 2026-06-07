"""
交易所 API 密钥模型 - secret 字段使用 AES 加密存储。
"""

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base, TimestampMixin


class ApiKey(Base, TimestampMixin):
    """交易所 API 密钥表"""

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="用户ID")
    exchange: Mapped[str] = mapped_column(String(16), nullable=False, comment="交易所名称")
    label: Mapped[str] = mapped_column(String(128), default="", comment="备注标签")
    api_key: Mapped[str] = mapped_column(String(512), nullable=False, comment="API Key（明文）")
    secret_key_encrypted: Mapped[str] = mapped_column(String(1024), nullable=False, comment="Secret Key（AES加密）")
    passphrase_encrypted: Mapped[str] = mapped_column(String(512), default="", comment="Passphrase（AES加密）")
    status: Mapped[str] = mapped_column(String(16), default="active", comment="状态：active/disabled")
    permissions: Mapped[str] = mapped_column(String(64), default="trade", comment="权限：trade/read_only")
