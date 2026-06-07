"""
币种符号标准化模块 - 不同交易所统一符号转换。
"""

SYMBOL_TO_EXCHANGE = {
    'BTC/USDT': {'binance': 'BTC/USDT:USDT','bybit': 'BTCUSDT','gate': 'BTC_USDT','bitget': 'BTCUSDT_UMCBL','okx': 'BTC-USDT-SWAP'},
    'ETH/USDT': {'binance': 'ETH/USDT:USDT','bybit': 'ETHUSDT','gate': 'ETH_USDT','bitget': 'ETHUSDT_UMCBL','okx': 'ETH-USDT-SWAP'},
}

def normalize(symbol: str, exchange: str) -> str:
    """将交易所的实际符号转换为统一的内部符号 BASE/QUOTE"""
    if '/' in symbol:
        return symbol
    for internal, ex_map in SYMBOL_TO_EXCHANGE.items():
        for ex_name, ex_symbol in ex_map.items():
            if ex_name == exchange and ex_symbol == symbol:
                return internal
    if len(symbol) > 4:
        return symbol[:-4] + '/' + symbol[-4:]
    return symbol

def to_exchange_symbol(internal: str, exchange: str) -> str:
    """将内部统一符号转换为指定交易所的符号"""
    if internal in SYMBOL_TO_EXCHANGE and exchange in SYMBOL_TO_EXCHANGE[internal]:
        return SYMBOL_TO_EXCHANGE[internal][exchange]
    base, quote = internal.split('/')
    seps = {'binance': '', 'bybit': '', 'okx': '-', 'gate': '_', 'bitget': ''}
    result = base + seps.get(exchange, '') + quote
    if exchange == 'okx': result += '-SWAP'
    elif exchange == 'bitget': result += '_UMCBL'
    return result
