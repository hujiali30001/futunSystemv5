"""
行情采集 Celery 定时任务 - 每 500ms 拉取各交易所行情，计算差价并推送。
"""
import json, logging
from celery import shared_task
from backend.core.exchange_adapter import ExchangeAdapter
logger = logging.getLogger('furun.market')
DEFAULT_EXCHANGES = ['binance', 'bybit', 'gate', 'bitget', 'okx']

@shared_task(name='backend.tasks.market_tasks.collect_market_data')
def collect_market_data():
    """定时行情采集任务（每 500ms）：拉取 ticker -> 计算差价 -> Redis 缓存 -> Pub/Sub 推送"""
    all_data = []
    for ex_name in DEFAULT_EXCHANGES:
        try:
            adapter = ExchangeAdapter(ex_name)
            tickers = adapter.fetch_tickers()
            for symbol, ticker in tickers.items():
                if ticker.get('last') and ticker.get('bid') and ticker.get('ask'):
                    all_data.append({'exchange': ex_name, 'symbol': symbol, 'last': ticker['last'], 'bid': ticker['bid'], 'ask': ticker['ask'], 'volume_24h': ticker.get('baseVolume', 0)})
        except Exception as e:
            logger.warning(f"行情采集失败 {ex_name}: {e}")
    if all_data:
        try:
            import redis; r = redis.Redis.from_url('redis://localhost:6379/0', decode_responses=True)
            r.setex('market:latest', 2, json.dumps(all_data)); r.publish('market:update', json.dumps({'count': len(all_data)}))
        except Exception as e:
            logger.warning(f"Redis 不可用: {e}")

@shared_task(name='backend.tasks.market_tasks.check_exchange_health')
def check_exchange_health():
    """交易所健康检查任务（每 60 秒）"""
    results = {}
    for ex_name in DEFAULT_EXCHANGES:
        try: results[ex_name] = ExchangeAdapter(ex_name).check_health()
        except Exception as e: results[ex_name] = {'status': 'error', 'error': str(e)}
    return results
