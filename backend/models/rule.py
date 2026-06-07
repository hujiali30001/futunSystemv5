"""
套利规则和模板模型 - 核心业务表：arbitrage_rules (50+字段) 和 arbitrage_templates。
"""
from datetime import datetime
from sqlalchemy import BigInteger, Integer, String, DECIMAL, JSON, DateTime, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base, TimestampMixin


class ArbitrageTemplate(Base, TimestampMixin):
    """套利模板表 - 可复用的规则模板"""
    __tablename__ = "arbitrage_templates"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="用户ID")
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="模板名称")
    long_exchange: Mapped[str] = mapped_column(String(16), default="", comment="做多交易所")
    short_exchange: Mapped[str] = mapped_column(String(16), default="", comment="做空交易所")
    long_trade_type: Mapped[str] = mapped_column(String(16), default="linear", comment="做多交易方式")
    short_trade_type: Mapped[str] = mapped_column(String(16), default="linear", comment="做空交易方式")
    hedge_total_amount: Mapped[float] = mapped_column(DECIMAL(30,8), default=0, comment="单侧对冲总额")
    hedge_spread_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="对冲差价(%)")
    clear_spread_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="清仓差价(%)")
    config_json: Mapped[dict] = mapped_column(JSON, default=dict, comment="完整模板配置(JSON)")


class ArbitrageRule(Base, TimestampMixin):
    """套利规则表 - 核心业务表，包含 50+ 字段"""
    __tablename__ = "arbitrage_rules"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="用户ID")
    template_id: Mapped[int] = mapped_column(BigInteger, nullable=True, comment="来源模板ID")
    name: Mapped[str] = mapped_column(String(128), default="", comment="规则名称")
    mode: Mapped[str] = mapped_column(String(16), default="live", comment="运行模式(live/simulation)")
    long_exchange: Mapped[str] = mapped_column(String(16), default="", comment="做多交易所")
    short_exchange: Mapped[str] = mapped_column(String(16), default="", comment="做空交易所")
    long_trade_type: Mapped[str] = mapped_column(String(16), default="linear", comment="做多交易方式(linear/inverse/spot)")
    short_trade_type: Mapped[str] = mapped_column(String(16), default="linear", comment="做空交易方式")
    long_symbol: Mapped[str] = mapped_column(String(32), default="", comment="做多交易对")
    short_symbol: Mapped[str] = mapped_column(String(32), default="", comment="做空交易对")
    long_open_fee: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="做多开仓手续费(%)")
    short_open_fee: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="做空开仓手续费(%)")
    long_close_fee: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="做多平仓手续费(%)")
    short_close_fee: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="做空平仓手续费(%)")
    long_leverage: Mapped[int] = mapped_column(Integer, default=1, comment="做多杠杆倍数")
    short_leverage: Mapped[int] = mapped_column(Integer, default=1, comment="做空杠杆倍数")
    funding_settle_mode: Mapped[str] = mapped_column(String(16), default="no_requirement", comment="资金费结算周期要求")
    net_funding_req_open: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="净资金费要求(%)(开仓)")
    min_funding_rate: Mapped[float] = mapped_column(DECIMAL(10,6), default=-100, comment="最小资金费率(%)")
    max_funding_rate: Mapped[float] = mapped_column(DECIMAL(10,6), default=100, comment="最大资金费率(%)")
    net_funding_keep_close: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="净资金费保持(%)(清仓)")
    hedge_total_amount: Mapped[float] = mapped_column(DECIMAL(30,8), default=0, comment="单侧对冲总额")
    hedge_spread_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="对冲差价(%)")
    min_hedge_amount: Mapped[float] = mapped_column(DECIMAL(30,8), default=0, comment="单笔最小对冲额")
    clear_spread_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="清仓差价(%)")
    max_hedge_amount: Mapped[float] = mapped_column(DECIMAL(30,8), default=0, comment="单笔最大对冲额")
    max_slippage_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0.1, comment="最大滑点保护(%)")
    open_amount_mode: Mapped[str] = mapped_column(String(32), default="fixed", comment="开仓额确定方式")
    clear_amount_mode: Mapped[str] = mapped_column(String(32), default="fixed", comment="清仓额确定方式")
    idle_auto_close_min: Mapped[int] = mapped_column(Integer, default=0, comment="闲置自动关闭(分钟)")
    near_liq_reduce_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="临近强平减仓(%)")
    liq_safe_distance_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="强减安全距离(%)")
    liq_redundancy_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="强减后冗余(%)")
    orderbook_spread_req_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="盘差要求(%)")
    near_liq_alert_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="距离强平提醒(%)")
    ban_open_liq_rate_pct: Mapped[float] = mapped_column(DECIMAL(10,6), default=0, comment="禁止开仓爆率(%)")
    keep_clear_ban_open_sec: Mapped[int] = mapped_column(Integer, default=0, comment="持续清仓禁止开仓(秒)")
    keep_open_ban_clear_sec: Mapped[int] = mapped_column(Integer, default=0, comment="持续开仓禁止清仓(秒)")
    gradient_hedge_config: Mapped[dict] = mapped_column(JSON, default=list, comment="梯度对冲配置")
    gradient_clear_config: Mapped[dict] = mapped_column(JSON, default=list, comment="清仓梯度配置")
    status: Mapped[str] = mapped_column(String(16), default="monitoring", comment="规则状态")
    total_profit: Mapped[float] = mapped_column(DECIMAL(30,8), default=0, comment="累计利润")
    total_trades: Mapped[int] = mapped_column(Integer, default=0, comment="累计交易次数")
    win_trades: Mapped[int] = mapped_column(Integer, default=0, comment="盈利次数")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True, comment="启动时间")
    stopped_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True, comment="停止时间")
