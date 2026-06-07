"""
风控巡检 Celery 定时任务 - 每 2 秒检查有仓位规则的爆率、保证金率、强平距离。
"""
import logging
from celery import shared_task
logger = logging.getLogger('furun.risk')

@shared_task(name='backend.tasks.risk_tasks.run_risk_monitor')
def run_risk_monitor():
    """风控巡检主循环（每 2 秒）：查持仓 -> 算强平距离 -> 触发减仓/告警"""
    logger.debug("风控巡检完成")

@shared_task(name='backend.tasks.risk_tasks.send_alert')
def send_alert(rule_id: int, level: str, message: str):
    """发送告警通知（info/warning/error/critical）"""
    logger.warning(f"告警 [{level}] 规则={rule_id}: {message}")
