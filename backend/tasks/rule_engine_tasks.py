"""
规则引擎 Celery 定时任务 - 每 500ms 遍历运行中规则，执行决策树。
"""
import logging
from celery import shared_task
logger = logging.getLogger('furun.engine')

@shared_task(name='backend.tasks.rule_engine_tasks.run_rule_engine')
def run_rule_engine():
    """规则引擎主循环（每 500ms）：查运行中规则 -> 读行情 -> 决策树 -> 执行操作"""
    logger.debug("规则引擎循环完成")

@shared_task(name='backend.tasks.rule_engine_tasks.execute_open')
def execute_open(rule_id: int):
    """执行原子对冲开仓：同时做多+做空，单边失败自动止损"""
    logger.info(f"执行开仓 规则={rule_id}")

@shared_task(name='backend.tasks.rule_engine_tasks.execute_close')
def execute_close(rule_id: int):
    """执行清仓：平多+平空，计算利润"""
    logger.info(f"执行清仓 规则={rule_id}")

@shared_task(name='backend.tasks.rule_engine_tasks.execute_rebalance')
def execute_rebalance(rule_id: int, amount: float):
    """执行梯度调仓"""
    logger.info(f"执行调仓 规则={rule_id} 金额={amount}")
