from datetime import datetime, timezone

from portfolio import load_portfolios, save_portfolios
from strategy import ASSETS, analyze_asset


PORTFOLIO_NAME = "Algorithmic Trader"

FEE_RATE = 0.001
MAX_POSITION_PERCENT = 0.25
MIN_TRADE_USD = 1.0


def get_equity(portfolio, prices):
    equity = portfolio["cash"]

    for symbol, position in portfolio["positions"].items():
        if symbol not in prices:
            raise ValueError(f"Missing price for {symbol}")

        equity += position["quantity"] * prices[symbol]

    return equity


def execute_buy(portfolio, symbol, price, timestamp, equity):
    if symbol in portfolio["positions"]:
        print(f"{symbol}: Position already exists")
        return False

    max_position_value = equity * MAX_POSITION_PERCENT

    # Keep total position exposure within the limit.
    trade_value = min(
        max_position_value,
        portfolio["cash"] / (1 + FEE_RATE)
    )

    if trade_value < MIN_TRADE_USD:
        print("Insufficient cash")
        return False

    fee = trade_value * FEE_RATE
    quantity = trade_value / price

    portfolio["cash"] -= trade_value + fee

    portfolio["positions"][symbol] = {
        "quantity": quantity,
        "entry_price": price,
        "entry_fee": fee,
        "opened_at": timestamp
    }

    portfolio["trades"].append({
        "time": timestamp,
        "symbol": symbol,
        "side": "BUY",
        "price": price,
        "quantity": quantity,
        "value": trade_value,
        "fee": fee
    })

    print(f"BUY {symbol}")
    print(f"Quantity: {quantity:.8f}")
    print(f"Price: ${price:.4f}")
    print(f"Value: ${trade_value:.2f}")
    print(f"Fee: ${fee:.4f}")

    return True


def execute_sell(portfolio, symbol, price, timestamp):
    if symbol not in portfolio["positions"]:
        return False

    position = portfolio["positions"][symbol]

    quantity = position["quantity"]
    trade_value = quantity * price
    fee = trade_value * FEE_RATE

    entry_cost = (
        quantity * position["entry_price"]
        + position["entry_fee"]
    )

    proceeds = trade_value - fee
    profit = proceeds - entry_cost

    portfolio["cash"] += proceeds

    portfolio["trades"].append({
        "time": timestamp,
        "symbol": symbol,
        "side": "SELL",
        "price": price,
        "quantity": quantity,
        "value": trade_value,
        "fee": fee,
        "profit": profit
    })

    del portfolio["positions"][symbol]

    print(f"SELL {symbol}")
    print(f"Value: ${trade_value:.2f}")
    print(f"Profit: ${profit:+.2f}")

    return True


def main():
    print("ALGORITHMIC TRADER")
    print("-" * 50)

    timestamp = datetime.now(timezone.utc).isoformat()

    portfolios = load_portfolios()
    portfolio = portfolios[PORTFOLIO_NAME]

    # Fetch and validate all market data before trading.
    results = {}

    for symbol in ASSETS:
        result = analyze_asset(symbol)
        results[symbol] = result

        print(
            f"{symbol}: {result['signal']} "
            f"({result['momentum_24h']:+.2f}%)"
        )

    prices = {
        symbol: result["price"]
        for symbol, result in results.items()
    }

    latest_candle = max(
        result["candle_time"]
        for result in results.values()
    )

    # Prevent duplicate trading on the same hourly candle.
    last_processed = portfolio.get("last_processed_candle")

    if last_processed == latest_candle:
        print("This candle has already been processed")
        print("Trader status: OK")
        return

    equity_before = get_equity(portfolio, prices)

    print("-" * 50)
    print(f"Starting equity: ${equity_before:.2f}")

    # Step 1: Sell existing positions with SELL signals.
    for symbol in list(portfolio["positions"]):
        if results[symbol]["signal"] == "SELL":
            execute_sell(
                portfolio,
                symbol,
                prices[symbol],
                timestamp
            )

    # Step 2: Select the strongest BUY candidate.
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

        current_equity = get_equity(portfolio, prices)

        execute_buy(
            portfolio,
            best["symbol"],
            best["price"],
            timestamp,
            current_equity
        )
    else:
        print("No new BUY opportunities")

    portfolio["last_processed_candle"] = latest_candle

    equity_after = get_equity(portfolio, prices)

    profit = equity_after - 100.0
    profit_percent = (profit / 100.0) * 100

    print("-" * 50)
    print(f"Cash: ${portfolio['cash']:.2f}")
    print(f"Equity: ${equity_after:.2f}")
    print(f"Total P/L: ${profit:+.2f}")
    print(f"Return: {profit_percent:+.2f}%")
    print(f"Open positions: {len(portfolio['positions'])}")

    save_portfolios(portfolios)

    print("Trader status: OK")


if __name__ == "__main__":
    main()
