"""Public spot market evidence for writing. Times are Unix seconds; prices in USDT."""
import json, math, time
from datetime import datetime, timezone, timedelta
from statistics import mean

BEIJING = timezone(timedelta(hours=8))
HOUR = 3600
STALE = 900

def endpoints(sym, venue):
    if venue == 'OKX':
        root = 'https://www.okx.com/api/v5/market/'
        return (root + f'ticker?instId={sym}-USDT',
                root + f'candles?instId={sym}-USDT&bar=1H&limit=168')
    root = 'https://fapi.binance.com/fapi/v1/' if venue=='Binance Futures' else 'https://api.binance.com/api/v3/'
    return (root + f'ticker/24hr?symbol={sym}USDT',
            root + f'klines?symbol={sym}USDT&interval=1h&limit=168')

def numeric(x):
    value = float(x)
    if not math.isfinite(value) or value < 0 or value > 1e25:
        raise ValueError('非法行情数字')
    return value

def fmt(v):
    return f'{v:.10f}'.rstrip('0').rstrip('.')

def pct(price, base):
    return round((price / base - 1) * 100, 4)

def ticker(sym, venue, raw):
    obj = json.loads(raw)
    if venue == 'OKX':
        row = obj['data'][0]
        if obj['code'] != '0' or row['instId'] != sym + '-USDT':
            raise ValueError('行情标识不匹配')
        keys = ('ts','last','open24h','high24h','low24h')
    else:
        row = obj
        if row['symbol'] != sym + 'USDT':
            raise ValueError('行情标识不匹配')
        keys = ('closeTime','lastPrice','openPrice','highPrice','lowPrice')
    ts, price, start, high, low = [numeric(row[k]) for k in keys]
    at = int(ts) // 1000
    if not -60 <= time.time() - at < STALE:
        raise ValueError('行情过期')
    if not (0 < low <= price <= high and start > 0):
        raise ValueError('价格范围错误')
    move = pct(price, start)
    return dict(kind='行情', name=venue, url=endpoints(sym, venue)[0], at=at,
                text=f'{sym}/USDT 现货 {fmt(price)} USDT，较24小时前 {move:+.2f}%，24小时低点 {fmt(low)}、高点 {fmt(high)} USDT。',
                move=move, price=price)

def bars(raw, venue, at):
    obj = json.loads(raw)
    okx = venue == 'OKX'
    if okx and obj['code'] != '0':
        raise ValueError('K 线服务异常')
    rows = obj['data'][::-1] if okx else obj
    hour = at // HOUR * HOUR
    if not 48 <= len(rows) <= 168:
        raise ValueError('K 线样本不足')
    candles = []
    for r in rows:
        ts = int(r[0])
        t = ts // 1000
        o,h,l,c,v = map(numeric,r[1:6])
        if ts % 3600000 or (candles and t != candles[-1]['at'] + HOUR):
            raise ValueError('小时线有缺口')
        if not (0 < l <= min(o,c) <= max(o,c) <= h):
            raise ValueError('K 线价格范围错误')
        if okx and t < hour and r[8] != '1':
            raise ValueError('历史小时未收盘')
        candles.append(dict(at=t, open=o, high=h, low=l, close=c, volume=v, closed=t<hour))
    if candles[-1]['at'] != hour:
        raise ValueError('K 线与行情不同时')
    return candles

def levels(finished, price):
    # Five-hour local extrema, augmented by the most recent 24-hour boundaries.
    lows = {min(x['low'] for x in finished[-24:]), min(x['low'] for x in finished)}
    highs = {max(x['high'] for x in finished[-24:]), max(x['high'] for x in finished)}
    for i in range(2,len(finished)-2):
        window = finished[i-2:i+3]
        if finished[i]['low'] == min(x['low'] for x in window):
            lows.add(finished[i]['low'])
        if finished[i]['high'] == max(x['high'] for x in window):
            highs.add(finished[i]['high'])
    below = sorted((x for x in lows if x < price),reverse=True)
    above = sorted(x for x in highs if x > price)
    # Do not present almost identical prints as two independent price targets.
    def distinct(points):
        if not points:
            return None, None
        other = next((x for x in points[1:] if abs(x/points[0]-1) >= .001),None)
        return points[0], other
    return distinct(below), distinct(above)

def analyze(sym, quote, candles):
    price, at, venue = quote['price'],quote['at'],quote['name']
    midnight = int(datetime.fromtimestamp(at,BEIJING).replace(hour=0,minute=0,second=0,microsecond=0).timestamp())
    day = [x for x in candles if x['at']>=midnight]
    if not day or day[0]['at'] != midnight or abs(candles[-1]['close']/price-1) > 0.03:
        raise ValueError('日内数据不完整或价格不同步')
    opening = day[0]['open']
    high = max(price,max(x['high'] for x in day))
    low = min(price,min(x['low'] for x in day))
    today, change = pct(price,opening), quote['move']
    direction = '大涨' if today>=3 else '大跌' if today<=-3 else '横盘' if abs(today)<.5 else '上涨' if today>0 else '下跌'
    finished = candles[:-1]
    average = mean(x['volume'] for x in finished[-25:-1])
    ratio = round(finished[-1]['volume']/average,2) if average else None
    volume = '均量不足' if ratio is None else '放量' if ratio>=1.5 else '缩量' if ratio<=.67 else '量能平稳'
    (s1,s2),(r1,r2) = levels(finished,price)
    focus = max(day[:-1],key=lambda b:abs(b['close']/b['open']-1),default=None)
    focus_at = focus['at'] if focus else None
    focus_move = pct(focus['close'],focus['open']) if focus else None
    focus_text = '' if not focus else f"今日已收盘小时中，{datetime.fromtimestamp(focus_at,BEIJING):%H}:00 起一小时涨跌幅最大（按绝对值），为 {focus_move:+.2f}%。"
    focus_ratio = None
    if focus:
        i = finished.index(focus)
        history = finished[i-24:i]
        base = mean(x['volume'] for x in history)
        if base:
            focus_ratio = round(focus['volume']/base,2)
            focus_text += f'该小时成交量为此前 24 小时均量的 {focus_ratio:.2f} 倍。'
        if focus['close'] > max(x['high'] for x in history):
            focus_text += '该小时收盘站上此前 24 根小时线高点。'
        elif focus['close'] < min(x['low'] for x in history):
            focus_text += '该小时收盘跌破此前 24 根小时线低点。'
    vol_text = '前 24 小时均量为零，量比无效。' if ratio is None else f'上一完整小时成交量为此前 24 小时均量的 {ratio:.2f} 倍（{volume}）。'
    up = ('上方暂无样本内阻力，需等待新的高点形成。' if r1 is None else
          f'若小时收盘突破阻力 {fmt(r1)} 并守住，' + (f'上方再看 {fmt(r2)}。' if r2 else '更高阻力待确认。'))
    down = ('下方暂无样本内支撑，需等待新的低点形成。' if s1 is None else
            f'若小时收盘跌破支撑 {fmt(s1)} 且未收复，' + (f'下方再看 {fmt(s2)}。' if s2 else '更低支撑待确认。'))
    if focus is finished[-1] and focus_ratio is not None:
        vol_text = ''
    angle = '放量了吗，下一处阻力在哪里？' if today>=.5 else '下行压力有多大，支撑在哪里？' if today<=-.5 else '区间何时可能打破？'
    title = f'{sym} 今日{direction} {abs(today):.2f}%，{angle}' if direction!='横盘' else f'{sym} 日内横盘，{angle}'
    brief = (f'截至北京时间 {datetime.fromtimestamp(at,BEIJING):%Y-%m-%d %H:%M}，{venue} {sym}/USDT 现货 {fmt(price)} USDT，'
             f'较今日零点开盘 {fmt(opening)} 变动 {today:+.2f}%（{direction}），日内区间 {fmt(low)}–{fmt(high)}，'
             f'滚动 24 小时 {change:+.2f}%。{focus_text}{vol_text}'
             f'参考最近 {len(finished)} 根已收盘小时线的五小时局部高低点及近 24 小时和全样本极值。'
             + (down+up if today<0 else up+down) + '价位仅供观察，量价与同期报道不能单独证明涨跌原因。')
    return dict(symbol=sym, name=venue, at=at, url=endpoints(sym,venue)[1], tickerUrl=quote['url'],
                price=price, today=today, change24h=change, open=opening, high=high, low=low,
                direction=direction, volumeRatio=ratio, volumeState=volume, support=s1, resistance=r1,
                nextSupport=s2, nextResistance=r2, focusVolumeRatio=focus_ratio, focusAt=focus_at, focusMove=focus_move,
                title=title, brief=brief, candles=candles)
