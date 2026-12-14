from datetime import datetime, timezone

from portfolio import load_portfolios, save_portfolios
from strategy import ASSETS, analyze_asset
from market_data import get_quote


PORTFOLIO_NAME = "Algorithmic Trader"

INITIAL_BALANCE = 100.0

FEE_RATE = 0.001

MAX_POSITION_PERCENT = 0.25
MAX_TOTAL_EXPOSURE = 0.50

MIN_TRADE_USD = 1.0


def get_equity(portfolio, prices):
    equity = portfolio["cash"]

    for symbol, position in portfolio["positions"].items():
        if symbol not in prices:
            raise ValueError(f"Missing price for {symbol}")

        equity += position["quantity"] * prices[symbol]

    return equity


def get_exposure(portfolio, prices):
    exposure = 0.0

    for symbol, position in portfolio["positions"].items():
        if symbol not in prices:
            raise ValueError(f"Missing price for {symbol}")

        exposure += position["quantity"] * prices[symbol]

    return exposure


def execute_buy(
    portfolio,
    symbol,
    price,
    timestamp,
    equity,
    prices=None
):
    if price <= 0:
        raise ValueError("Invalid BUY price")

    if symbol in portfolio["positions"]:
        print(f"{symbol}: Position already exists")
        return False

    if equity <= 0:
        print("Invalid portfolio equity")
        return False

    max_position_value = equity * MAX_POSITION_PERCENT

    # Check total portfolio exposure.
    if prices is not None:
        current_exposure = get_exposure(portfolio, prices)

        max_total_value = equity * MAX_TOTAL_EXPOSURE

        bid_price = prices.get(symbol)

        if bid_price is None or bid_price <= 0:
            raise ValueError("Missing valid BID price")

        bid_ask_ratio = bid_price / price

        # Account for fees and spread when limiting exposure.
        denominator = (
            bid_ask_ratio
            + MAX_TOTAL_EXPOSURE
            * (1 - bid_ask_ratio + FEE_RATE)
        )

        available_exposure = max(
            0.0,
            (max_total_value - current_exposure)
            / denominator
        )

        max_position_value = min(
            max_position_value,
            available_exposure
        )

    trade_value = min(
        max_position_value,
        portfolio["cash"] / (1 + FEE_RATE)
    )
    if prices is not None:
        trade_value = min(
            trade_value,
            available_exposure
        )
    if trade_value < MIN_TRADE_USD:
        print(f"{symbol}: Insufficient cash or exposure limit")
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
    if price <= 0:
        raise ValueError("Invalid SELL price")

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
