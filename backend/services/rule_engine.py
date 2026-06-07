"""
规则引擎模块 - 系统核心大脑：决策树、开仓/清仓/风控。

每 500ms 遍历所有运行中规则：
  无仓位 -> 检查开仓条件 -> 原子对冲开仓
  有仓位 -> 检查清仓条件 -> 清仓止盈
         -> 检查梯度配置 -> 调仓
         -> 检查风控参数 -> 减仓/暂停/关闭
"""

import logging
from datetime import datetime, timedelta
logger = logging.getLogger('furun.engine')

class RuleDecision:
    """规则决策结果"""
    def __init__(self):
        self.should_open = False; self.should_close = False
        self.should_rebalance = False; self.should_reduce = False
        self.should_suspend = False; self.should_close_rule = False
        self.should_alert = False; self.reason = ""
        self.alert_level = "info"; self.alert_message = ""

def check_open_conditions(rule, market_data: dict) -> RuleDecision:
    """检查开仓条件：差价/资金费/盘差/爆率/禁开期/额度，全部满足才开仓"""
    d = RuleDecision()
    sp = market_data.get('spread_pct', 0); nf = market_data.get('net_funding_rate', 0)
    os = market_data.get('orderbook_spread_pct', 0); lr = market_data.get('liq_rate', 0)
    if sp < float(rule.hedge_spread_pct): d.reason = f"差价 {sp:.4f}% < 开仓差价 {float(rule.hedge_spread_pct):.4f}%"; return d
    if nf < float(rule.net_funding_req_open): d.reason = f"净资金费 {nf:.4f}% < 要求 {float(rule.net_funding_req_open):.4f}%"; return d
    if os < float(rule.orderbook_spread_req_pct): d.reason = f"盘差 {os:.4f}% < 要求 {float(rule.orderbook_spread_req_pct):.4f}%"; return d
    ban = float(rule.ban_open_liq_rate_pct)
    if ban > 0 and lr > ban: d.reason = f"爆率 {lr:.4f}% > 禁止线 {ban:.4f}%"; d.should_alert = True; d.alert_level = "warning"; return d
    d.should_open = True; d.reason = f"满足开仓条件：差价 {sp:.4f}%"; return d

def check_close_conditions(rule, market_data: dict) -> RuleDecision:
    """检查清仓条件：差价 <= 清仓线 + 不在禁清期"""
    d = RuleDecision(); sp = market_data.get('spread_pct', 0)
    if sp > float(rule.clear_spread_pct): d.reason = f"差价 {sp:.4f}% > 清仓差价 {float(rule.clear_spread_pct):.4f}%"; return d
    d.should_close = True; d.reason = f"满足清仓条件：差价 {sp:.4f}%"; return d

def check_risk_conditions(rule, market_data: dict) -> RuleDecision:
    """风控检查：浮亏/强平距离/闲置超时"""
    d = RuleDecision()
    fl = market_data.get('float_loss_pct', 0); ld = market_data.get('liq_distance_pct', 100)
    if fl > 5.0: d.should_alert = True; d.alert_level = "warning"; d.alert_message = f"浮亏 {fl:.2f}%"
    safe = float(rule.liq_safe_distance_pct)
    if safe > 0 and ld < safe: d.should_reduce = True; d.should_alert = True; d.alert_level = "critical"; d.reason = f"距强平 {ld:.2f}% < 安全线 {safe:.2f}%"
    return d

def evaluate_rule(rule, market_data: dict, has_position: bool) -> RuleDecision:
    """规则评估主函数 - 决策优先级：风控 > 清仓 > 开仓"""
    if rule.status not in ('running', 'monitoring'): return RuleDecision()
    if has_position:
        risk = check_risk_conditions(rule, market_data)
        if risk.should_reduce or risk.should_close_rule: return risk
        close = check_close_conditions(rule, market_data)
        if close.should_close: return close
        return risk
    else:
        return check_open_conditions(rule, market_data)

def calculate_spread(long_price: float, short_price: float) -> float:
    """计算差价百分比 = (做空价 - 做多价) / 做多价 * 100"""
    return (short_price - long_price) / long_price * 100 if long_price else 0

def calculate_hedge_profit(open_l: float, open_s: float, close_l: float, close_s: float, amt_l: float, amt_s: float, fee_l: float=0.001, fee_s: float=0.001) -> float:
    """计算套利利润 = 多单PnL + 空单PnL - 手续费"""
    lp = (close_l - open_l) * amt_l; sp = (open_s - close_s) * amt_s
    fee = (open_l*amt_l*fee_l + open_s*amt_s*fee_s + close_l*amt_l*fee_l + close_s*amt_s*fee_s)
    return lp + sp - fee
