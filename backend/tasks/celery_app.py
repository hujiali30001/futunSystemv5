"""
Celery 应用配置 - 定义 Celery 实例、任务队列和定时调度。
"""
from celery import Celery
from backend.config import get_settings
settings = get_settings()
celery_app = Celery('furun', broker=settings.CELERY_BROKER_URL, backend=settings.CELERY_RESULT_BACKEND)
celery_app.conf.update(task_serializer='json', accept_content=['json'], result_serializer='json', timezone='Asia/Shanghai', enable_utc=True, task_track_started=True, task_time_limit=30*60, task_soft_time_limit=25*60, worker_prefetch_multiplier=1, worker_max_tasks_per_child=1000)
celery_app.conf.beat_schedule = {
    'collect-market-data': {'task': 'backend.tasks.market_tasks.collect_market_data', 'schedule': 0.5},
    'run-rule-engine': {'task': 'backend.tasks.rule_engine_tasks.run_rule_engine', 'schedule': 0.5},
    'run-risk-monitor': {'task': 'backend.tasks.risk_tasks.run_risk_monitor', 'schedule': 2.0},
    'check-exchange-health': {'task': 'backend.tasks.market_tasks.check_exchange_health', 'schedule': 60.0},
}
celery_app.autodiscover_tasks(['backend.tasks'])
