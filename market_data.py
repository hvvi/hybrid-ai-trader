import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen

ASSETS = ["BTC-USD", "ETH-USD", "SOL-USD"]
BASE_URL = "https://api.exchange.coinbase.com/products"


def get_price(symbol):
    url = f"{BASE_URL}/{symbol}/ticker"
    request = Request(
        url,
        headers={"User-Agent": "HybridAITrader/1.0"}
    )

    with urlopen(request, timeout=15) as response:
        data = json.load(response)

    price = float(data["price"])

    if price <= 0:
        raise ValueError("Invalid price")

    return price


def main():
    print("MARKET DATA")
    print("Time:", datetime.now(timezone.utc).isoformat())

    success = 0

    for symbol in ASSETS:
        try:
            price = get_price(symbol)
            print(f"{symbol}: ${price:,.2f}")
            success += 1
        except Exception as error:
            print(f"{symbol}: ERROR - {error}")

    if success != len(ASSETS):
        raise RuntimeError("Some market prices are unavailable")

    print("Market data status: OK")


if __name__ == "__main__":
    main()
