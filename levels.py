"""USDT spot market snapshot. No account or third-party dependency needed."""
import argparse
import json
import re
import time
from urllib.request import urlopen, Request
import market_evidence as m


def demo():
    hour = int(time.time()) // 3600 * 3600
    rows = [[(hour-i*3600)*1000,100,102,98,100,200 if i==1 else 100]
            for i in range(72,-1,-1)]
    candles = m.bars(json.dumps(rows), 'Binance', hour)
    return m.analyze('DEMO', dict(price=100, at=hour, name='Synthetic',
                                 move=0, url=''), candles)


def live(symbol, venue):
    if not re.fullmatch('[A-Z0-9]{2,15}', symbol):
        raise ValueError('请输入基础资产代码，例如 BTC')
    ticker, candles = m.endpoints(symbol, venue)
    with urlopen(Request(ticker, headers={"User-Agent":"MarketLevels/1.0"}), timeout=12) as res:
        q = m.ticker(symbol, venue, res.read())
    with urlopen(Request(candles, headers={"User-Agent":"MarketLevels/1.0"}), timeout=12) as res:
        bars = m.bars(res.read(), venue, q['at'])
    return m.analyze(symbol, q, bars)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('symbol', nargs='?', type=str.upper)
    parser.add_argument('--venue', choices=['OKX','Binance'], default='Binance')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        data = live(args.symbol, args.venue) if args.symbol else demo()
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        parser.error(str(exc))
    keys = ('name','symbol','at','price','today','support','resistance','volumeRatio')
    print(json.dumps({k:data[k] for k in keys}) if args.json else data['brief'])
