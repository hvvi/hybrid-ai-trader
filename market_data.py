import json
import math
from datetime import datetime, timezone
from urllib.request import Request, urlopen

ASSETS = ["BTC-USD", "ETH-USD", "SOL-USD"]

BASE_URL = "https://api.exchange.coinbase.com/products"

MAX_QUOTE_AGE_SECONDS = 120
MAX_SPREAD_PERCENT = 1.0


def get_quote(symbol):
    url = f"{BASE_URL}/{symbol}/ticker"

    request = Request(
        url,
        headers={
            "User-Agent": "HybridAITrader/1.0",
            "Accept": "application/json"
        }
    )

    with urlopen(request, timeout=15) as response:
        data = json.load(response)

    price = float(data["price"])
    bid = float(data["bid"])
    ask = float(data["ask"])

    if not all(
        math.isfinite(value) and value > 0
        for value in (price, bid, ask)
    ):
        raise ValueError("Invalid quote prices")

    if bid > ask:
        raise ValueError("Bid exceeds ask")

    quote_time = datetime.fromisoformat(
        data["time"].replace("Z", "+00:00")
    )

    now = datetime.now(timezone.utc)

    age = (now - quote_time).total_seconds()

    if age < -30 or age > MAX_QUOTE_AGE_SECONDS:
        raise ValueError(
            f"Stale or invalid quote: {age:.1f} seconds"
        )

    spread = ask - bid
    spread_percent = spread / ask * 100

    if spread_percent > MAX_SPREAD_PERCENT:
        raise ValueError(
            f"Spread too wide: {spread_percent:.2f}%"
        )

    return {
        "symbol": symbol,
        "price": price,
        "bid": bid,
        "ask": ask,
        "spread": spread,
        "spread_percent": spread_percent,
        "quote_time": quote_time.isoformat()
    }


def get_price(symbol):
    return get_quote(symbol)["price"]


def main():
    print("MARKET QUOTES")
    print("Time:", datetime.now(timezone.utc).isoformat())
    print("-" * 60)

    errors = []

    for symbol in ASSETS:
        try:
            quote = get_quote(symbol)

            print(f"\nAsset: {symbol}")
            print(f"Last: ${quote['price']:,.4f}")
            print(f"Bid:  ${quote['bid']:,.4f}")
            print(f"Ask:  ${quote['ask']:,.4f}")
            print(f"Spread: {quote['spread_percent']:.4f}%")
            print(f"Time: {quote['quote_time']}")

        except Exception as error:
            errors.append(symbol)
            print(f"{symbol}: ERROR - {error}")

    if errors:
        raise RuntimeError(
            "Quote validation failed: " + ", ".join(errors)
        )

    print("\nMarket quotes status: OK")


if __name__ == "__main__":
    main()
