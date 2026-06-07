"""
用户模型模块

定义用户表、角色权限枚举和密码处理逻辑。
使用 PBKDF2-SHA256 进行密码哈希（通过 hashlib 标准库，无额外依赖）。
"""

import enum
import hashlib
import os
from sqlalchemy import Integer, String, Boolean, DECIMAL, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, TimestampMixin


def hash_password(password: str) -> str:
    """
    使用 PBKDF2-SHA256 + 随机盐 对密码进行哈希。

    参数:
        password: str - 原始明文密码

    返回:
        str - 格式为 "salt" 的密码字符串
    """
    salt = os.urandom(32)  # 32 字节随机盐
    key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
    return salt.hex() + '$' + key.hex()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    验证明文密码是否与存储的哈希值匹配。

    参数:
        plain_password: str - 待验证的明文密码
        hashed_password: str - 格式为 "salt" 的存储密码

    返回:
        bool - 匹配返回 True，否则返回 False
    """
    salt_hex, key_hex = hashed_password.split('$')
    salt = bytes.fromhex(salt_hex)
    key = bytes.fromhex(key_hex)
    new_key = hashlib.pbkdf2_hmac('sha256', plain_password.encode('utf-8'), salt, 100000)
    return new_key == key


class UserRole(str, enum.Enum):
    """用户角色枚举：超级管理员/管理员/交易者/只读"""
    SUPER_ADMIN = "super_admin"  # 超级管理员：全部权限
    ADMIN = "admin"              # 管理员：客户管理 + 公告 + 监控
    TRADER = "trader"            # 交易者：自己的规则和资产
    READONLY = "readonly"        # 只读用户：仅查看


class UserStatus(str, enum.Enum):
    """用户状态枚举：正常/禁用"""
    ACTIVE = "active"
    DISABLED = "disabled"


class User(Base, TimestampMixin):
    """
    用户表。

    存储用户的基本信息、认证凭据和通知配置。
    密码使用 PBKDF2-SHA256 哈希存储，原始密码绝不落盘。
    """
    __tablename__ = "users"

    # 自增主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, comment="自增主键")

    # 登录用户名，全局唯一
    username: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, comment="登录用户名"
    )

    # PBKDF2-SHA256 哈希后的密码（格式：salt）
    password_hash: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="PBKDF2-SHA256 密码哈希"
    )

    # 显示昵称
    nickname: Mapped[str] = mapped_column(
        String(64), default="", comment="显示昵称"
    )

    # 邮箱地址
    email: Mapped[str] = mapped_column(
        String(128), default="", comment="邮箱地址"
    )

    # 用户角色，默认为交易者
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole), default=UserRole.TRADER, nullable=False, comment="用户角色"
    )

    # 账户状态
    status: Mapped[UserStatus] = mapped_column(
        SAEnum(UserStatus), default=UserStatus.ACTIVE, nullable=False, comment="账户状态"
    )

    # 声音提醒开关（默认开启）
    sound_alert_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, comment="声音提醒开关"
    )

    # 浮亏提醒阈值(%)：仓位浮亏超过此值时触发警告
    float_loss_alert_pct: Mapped[float] = mapped_column(
        DECIMAL(10, 6), default=5.0, comment="浮亏提醒阈值(%)"
    )

    # Telegram 通知：用户绑定的 chat_id
    telegram_chat_id: Mapped[str] = mapped_column(
        String(64), default="", comment="Telegram Chat ID"
    )

    # 钉钉通知：Webhook URL
    dingtalk_webhook: Mapped[str] = mapped_column(
        String(256), default="", comment="钉钉 Webhook URL"
    )

    def set_password(self, password: str) -> None:
        """
        设置密码：对原始密码进行 PBKDF2-SHA256 哈希后存储。

        参数:
            password: str - 原始明文密码，不保存原始值
        """
        self.password_hash = hash_password(password)

    def verify_password(self, password: str) -> bool:
        """
        验证密码：检查待验证密码是否与存储的哈希值匹配。

        参数:
            password: str - 待验证的明文密码

        返回:
            bool - 密码正确返回 True，否则返回 False
        """
        return verify_password(password, self.password_hash)
