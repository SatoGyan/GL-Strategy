# Top F&O Gainers & Losers

Defaults: NSE F&O, top 20 gainers and losers, maximum one active position, one lot, PAPER mode, 20-point stop, 40-point target, MIS.

The ranking engine sorts eligible instruments by percentage change. Gainers descend and losers ascend. Instrument eligibility and volume are filters. Ranking alone is not a trade signal: CE requires configured trend and breakout confirmation; PE requires trend and breakdown confirmation. Open=Low and Open=High are optional filters.

The current preview endpoint ranks supplied quote payloads for deterministic development/testing. It does not fetch live Shoonya data and must not be described as a live scanner.
