import json
import math
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ASSETS = ["BTC-USD", "ETH-USD", "SOL-USD"]

BASE_URL = "https://api.exchange.coinbase.com/products"

GRANULARITY = 3600
EMA_FAST = 12
EMA_SLOW = 26

BUY_MOMENTUM = 1.0
SELL_MOMENTUM = -1.0

MIN_CANDLES = 50


def fetch_candles(symbol):
    params = urlencode({
        "granularity": GRANULARITY
    })

    url = f"{BASE_URL}/{symbol}/candles?{params}"

    request = Request(
        url,
        headers={
            "User-Agent": "HybridAITrader/1.0",
            "Accept": "application/json"
        }
    )

    with urlopen(request, timeout=20) as response:
        data = json.load(response)

    if not isinstance(data, list):
        raise ValueError("Invalid API response")

    candles = []

    for item in data:
        if not isinstance(item, list) or len(item) < 5:
            continue

        timestamp = int(item[0])
        close = float(item[4])

        if not math.isfinite(close) or close <= 0:
            continue

        candles.append({
            "time": timestamp,
            "close": close
        })

    candles.sort(key=lambda x: x["time"])

    # Exclude the current incomplete hourly candle.
    now = int(datetime.now(timezone.utc).timestamp())

    candles = [
        candle
        for candle in candles
        if candle["time"] + GRANULARITY <= now
    ]

    # Remove duplicate timestamps.
    unique = {
        candle["time"]: candle
        for candle in candles
    }

    candles = [
        unique[key]
        for key in sorted(unique)
    ]

    if len(candles) < MIN_CANDLES:
        raise ValueError("Not enough historical candles")

    # Reject stale market data.
    if now - candles[-1]["time"] > GRANULARITY * 3:
        raise ValueError("Market data is stale")

    return candles


def calculate_ema(prices, period):
    if len(prices) < period:
        raise ValueError("Not enough prices for EMA")

    multiplier = 2 / (period + 1)

    ema = sum(prices[:period]) / period

    for price in prices[period:]:
        ema = (
            price * multiplier
            + ema * (1 - multiplier)
        )

    return ema


def calculate_momentum(prices, periods=24):
    if len(prices) <= periods:
        raise ValueError("Not enough prices for momentum")

    current = prices[-1]
    previous = prices[-1 - periods]

    return (current / previous - 1) * 100


def analyze_asset(symbol):
    candles = fetch_candles(symbol)

    prices = [
        candle["close"]
        for candle in candles
    ]

    price = prices[-1]

    ema_fast = calculate_ema(prices, EMA_FAST)
    ema_slow = calculate_ema(prices, EMA_SLOW)

    momentum = calculate_momentum(prices)

    if momentum >= BUY_MOMENTUM and ema_fast > ema_slow:
        signal = "BUY"

    elif momentum <= SELL_MOMENTUM and ema_fast < ema_slow:
        signal = "SELL"

    else:
        signal = "HOLD"

    return {
        "symbol": symbol,
        "price": round(price, 4),
        "momentum_24h": round(momentum, 2),
        "ema_fast": round(ema_fast, 4),
        "ema_slow": round(ema_slow, 4),
        "signal": signal,
        "candle_time": datetime.fromtimestamp(
            candles[-1]["time"],
            timezone.utc
        ).isoformat()
    }


def main():
    print("ALGORITHMIC STRATEGY")
    print(
        "Time:",
        datetime.now(timezone.utc).isoformat()
    )

    print("-" * 60)

    results = []
    errors = []

    for symbol in ASSETS:
        try:
            result = analyze_asset(symbol)

            results.append(result)

            print(f"\nAsset: {symbol}")
            print(f"Price: ${result['price']:,.4f}")
            print(f"Momentum 24h: {result['momentum_24h']:+.2f}%")
            print(f"EMA 12: {result['ema_fast']:.4f}")
            print(f"EMA 26: {result['ema_slow']:.4f}")
            print(f"Signal: {result['signal']}")

        except Exception as error:
            errors.append(symbol)
            print(f"\n{symbol}: ERROR - {error}")

    print("\n" + "-" * 60)

    buy_candidates = [
        item for item in results
        if item["signal"] == "BUY"
    ]

    buy_candidates.sort(
        key=lambda item: item["momentum_24h"],
        reverse=True
    )

    if buy_candidates:
        best = buy_candidates[0]

        print("BEST BUY CANDIDATE:", best["symbol"])
        print("MOMENTUM:", best["momentum_24h"], "%")

    else:
        print("NO BUY SIGNALS")

    if errors:
        raise RuntimeError(
            "Strategy analysis failed for: "
            + ", ".join(errors)
        )

    print("Strategy status: OK")


if __name__ == "__main__":
    main()
