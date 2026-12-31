# Market Levels · 小时线行情观察

一个零依赖的 Python 命令行工具。输入币种，查看 USDT 现货的日内变化、小时量比和相邻支撑阻力。无需交易所账号，不下单。

## 快速运行

Python 3.9+，在项目目录运行。第一条使用离线模拟数据，其余行情命令需要能访问对应交易所的公开接口。

~~~sh
python levels.py
python levels.py BTC --venue OKX
python levels.py ETH --venue Binance --json
python -m unittest -v
~~~

离线示例中，价格为 100，支撑为 98，阻力为 102。刚收盘一小时成交量为 200，此前 24 小时均量为 100，量比为 2。

## 如何读结果

- today 是相对北京时间零点开盘的涨跌百分比。at 是 Unix 秒。
- 关键位取已收盘小时线的五小时局部极值、最近 24 小时及整个样本极值，在现价上下分别就近选取。突破样本边界时对应值为空。
- volumeRatio 比较最近一根完整小时线与此前 24 根。当前未收盘线只参与日内区间。
- 行情过期、小时线缺失或价格不同步时退出。接近整点时可稍后重新运行。

数据来自 [OKX](https://www.okx.com/) 或 [Binance](https://www.binance.com/) 公开现货接口。各市场价格可能不同，历史极值不能预测未来收益。
