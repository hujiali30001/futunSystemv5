"""
交易所统一适配器层 - 封装 ccxt 库，提供统一的交易接口。
"""

import time
import logging
import ccxt

logger = logging.getLogger('furun.exchange')

EXCHANGE_OPTIONS = {
    'binance': {'defaultType': 'swap'},
    'bybit': {'defaultType': 'swap'},
    'gate': {'defaultType': 'swap'},
    'bitget': {'defaultType': 'swap'},
    'okx': {'defaultType': 'swap'},
}


def with_retry(max_retries=3, base_delay=1):
    """指数退避重试装饰器：首次等 1s，第二次 2s，第三次 4s。最多重试 3 次。"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt)
                        logger.warning(f"重试 {attempt+1}/{max_retries}，{delay}秒后: {e}")
                        time.sleep(delay)
            raise last_error
        return wrapper
    return decorator


class ExchangeAdapter:
    """交易所适配器。封装 ccxt 交易所实例，提供统一的 API 调用接口。"""

    def __init__(self, exchange_name, api_key='', secret='', passphrase=''):
        self.name = exchange_name
        exchange_class = getattr(ccxt, exchange_name)
        config = {'apiKey': api_key, 'secret': secret, 'enableRateLimit': True}
        if passphrase:
            config['password'] = passphrase
        if exchange_name in EXCHANGE_OPTIONS:
            config['options'] = EXCHANGE_OPTIONS[exchange_name]
        self._exchange = exchange_class(config)
        self._retry = with_retry(max_retries=3)

    def fetch_tickers(self, symbols=None):
        """拉取所有交易对的实时价格。一次 API 调用获取全部。"""
        return self._retry(lambda: self._exchange.fetch_tickers(symbols))()

    def fetch_ticker(self, symbol):
        """拉取单个交易对的实时价格"""
        return self._retry(lambda: self._exchange.fetch_ticker(symbol))()

    def create_order(self, symbol, order_type, side, amount, price=None):
        """创建订单（limit/market）"""
        return self._retry(lambda: self._exchange.create_order(symbol, order_type, side, amount, price))()

    def fetch_positions(self, symbols=None):
        """获取当前持仓信息"""
        return self._retry(lambda: self._exchange.fetch_positions(symbols))()

    def fetch_balance(self):
        """获取账户余额"""
        return self._retry(lambda: self._exchange.fetch_balance())()

    def fetch_funding_rate(self, symbol):
        """获取资金费率"""
        return self._retry(lambda: self._exchange.fetch_funding_rate(symbol))()

    def check_health(self) -> dict:
        """检测交易所 API 是否可达。返回 {'status': 'ok', 'latency_ms': 150}"""
        start = time.time()
        try:
            self._exchange.fetch_time()
            latency = (time.time() - start) * 1000
            return {'status': 'ok', 'latency_ms': round(latency, 1)}
        except Exception as e:
            return {'status': 'error', 'error': str(e)}
