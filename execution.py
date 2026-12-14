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

    if portfolio.get("trading_halted", False):
        print("BUY blocked: trading halted")
        return False

    if symbol in portfolio["positions"]:
        print(f"{symbol}: Position already exists")
        return False

    if equity <= 0:
        print("Invalid portfolio equity")
        return False

    max_position_value = equity * MAX_POSITION_PERCENT

    if prices is not None:
        current_exposure = get_exposure(portfolio, prices)

        max_total_value = equity * MAX_TOTAL_EXPOSURE

        bid_price = prices.get(symbol)

        if bid_price is None or bid_price <= 0:
            raise ValueError("Missing valid BID price")

        bid_ask_ratio = bid_price / price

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
