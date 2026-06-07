"""
订单模型模块 - 对冲订单表，记录每次开仓/清仓操作。
"""
from datetime import datetime
from sqlalchemy import BigInteger, DECIMAL, String, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base, TimestampMixin


class HedgingOrder(Base, TimestampMixin):
    """对冲订单表"""
    __tablename__ = "hedging_orders"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    rule_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="关联规则ID")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="用户ID")
    symbol: Mapped[str] = mapped_column(String(32), default="", comment="交易对")
    order_type: Mapped[str] = mapped_column(String(16), default="open", comment="订单类型(open/close)")
    long_exchange: Mapped[str] = mapped_column(String(16), default="", comment="做多交易所")
    long_amount: Mapped[float] = mapped_column(DECIMAL(30, 8), default=0, comment="做多数量")
    long_avg_price: Mapped[float] = mapped_column(DECIMAL(30, 8), default=0, comment="做多均价")
    long_status: Mapped[str] = mapped_column(String(16), default="pending", comment="做多状态")
    short_exchange: Mapped[str] = mapped_column(String(16), default="", comment="做空交易所")
    short_amount: Mapped[float] = mapped_column(DECIMAL(30, 8), default=0, comment="做空数量")
    short_avg_price: Mapped[float] = mapped_column(DECIMAL(30, 8), default=0, comment="做空均价")
    short_status: Mapped[str] = mapped_column(String(16), default="pending", comment="做空状态")
    spread_pct: Mapped[float] = mapped_column(DECIMAL(10, 6), default=0, comment="开仓对冲差价(%)")
    clear_spread_pct: Mapped[float] = mapped_column(DECIMAL(10, 6), default=0, comment="清仓差价(%)")
    profit: Mapped[float] = mapped_column(DECIMAL(30, 8), default=0, comment="套利利润(USDT)")
    status: Mapped[str] = mapped_column(String(16), default="hedging", comment="状态(hedging/completed/failed)")
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True, comment="执行时间")
