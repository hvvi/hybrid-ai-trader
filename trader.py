from datetime import datetime, timezone

from portfolio import load_portfolios, save_portfolios
from strategy import ASSETS, analyze_asset
from market_data import get_quote

from execution import (
    execute_buy,
    execute_sell,
    get_equity,
    get_exposure
)


PORTFOLIO_NAME = "Algorithmic Trader"
INITIAL_BALANCE = 100.0


def get_market_snapshot():
    results = {}
    quotes = {}

    # Analyze all assets before making any changes.
    for symbol in ASSETS:
        result = analyze_asset(symbol)
        quote = get_quote(symbol)

        results[symbol] = result
        quotes[symbol] = quote

        print(
            f"{symbol}: {result['signal']} "
            f"({result['momentum_24h']:+.2f}%)"
        )

        print(
            f"  BID: ${quote['bid']:.4f} "
            f"ASK: ${quote['ask']:.4f}"
        )

    return results, quotes


def main():
    print("ALGORITHMIC TRADER")
    print("-" * 50)

    timestamp = datetime.now(timezone.utc).isoformat()

    portfolios = load_portfolios()
    portfolio = portfolios[PORTFOLIO_NAME]

    results, quotes = get_market_snapshot()

    # Use BID for portfolio valuation.
    bid_prices = {
        symbol: quote["bid"]
        for symbol, quote in quotes.items()
    }

    latest_candle = max(
        result["candle_time"]
        for result in results.values()
    )

    last_processed = portfolio.get("last_processed_candle")

    if last_processed == latest_candle:
        print("This candle has already been processed")
        print("Trader status: OK")
        return

    equity_before = get_equity(
        portfolio,
        bid_prices
    )

    print("-" * 50)
    print(f"Starting equity: ${equity_before:.2f}")

    # Step 1: Sell existing positions at BID.
    for symbol in list(portfolio["positions"]):
        if results[symbol]["signal"] == "SELL":
            execute_sell(
                portfolio,
                symbol,
                quotes[symbol]["bid"],
                timestamp
            )

    # Step 2: Find the strongest BUY candidate.
    candidates = [
        result
        for result in results.values()
        if result["signal"] == "BUY"
        and result["symbol"] not in portfolio["positions"]
    ]

    candidates.sort(
        key=lambda item: item["momentum_24h"],
        reverse=True
    )

    if candidates:
        best = candidates[0]
        symbol = best["symbol"]

        current_equity = get_equity(
            portfolio,
            bid_prices
        )

        execute_buy(
            portfolio,
            symbol,
            quotes[symbol]["ask"],
            timestamp,
            current_equity,
            prices=bid_prices
        )

    else:
        print("No new BUY opportunities")

    portfolio["last_processed_candle"] = latest_candle

    equity_after = get_equity(
        portfolio,
        bid_prices
    )

    exposure = get_exposure(
        portfolio,
        bid_prices
    )

    exposure_percent = (
        exposure / equity_after * 100
        if equity_after > 0
        else 0
    )

    profit = equity_after - INITIAL_BALANCE
    profit_percent = (
        profit / INITIAL_BALANCE * 100
    )

    print("-" * 50)
    print(f"Cash: ${portfolio['cash']:.2f}")
    print(f"Equity: ${equity_after:.2f}")
    print(f"Total P/L: ${profit:+.2f}")
    print(f"Return: {profit_percent:+.2f}%")
    print(f"Exposure: {exposure_percent:.2f}%")
    print(f"Open positions: {len(portfolio['positions'])}")

    save_portfolios(portfolios)

    print("Trader status: OK")


if __name__ == "__main__":
    main()
