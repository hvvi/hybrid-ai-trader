from datetime import datetime, timezone

from execution import get_equity, execute_sell


MAX_DRAWDOWN = 0.15
INITIAL_BALANCE = 100.0


def check_risk(portfolio, bid_prices):
    equity = get_equity(portfolio, bid_prices)

    peak = max(
        portfolio.get("peak_equity", INITIAL_BALANCE),
        equity
    )

    portfolio["peak_equity"] = peak

    drawdown = (
        (peak - equity) / peak
        if peak > 0
        else 0.0
    )

    portfolio["drawdown"] = round(drawdown, 6)

    if portfolio.get("trading_halted", False):
        return False

    if drawdown >= MAX_DRAWDOWN:
        portfolio["trading_halted"] = True
        portfolio["halted_at"] = (
            datetime.now(timezone.utc).isoformat()
        )

        print("RISK LIMIT TRIGGERED")
        print(f"Drawdown: {drawdown * 100:.2f}%")

        return False

    return True


def enforce_risk(portfolio, bid_prices):
    allowed = check_risk(portfolio, bid_prices)

    if allowed:
        return True

    timestamp = datetime.now(timezone.utc).isoformat()

    print("TRADING HALTED")

    for symbol in list(portfolio["positions"]):
        if symbol not in bid_prices:
            raise ValueError(
                f"Missing BID price for {symbol}"
            )

        execute_sell(
            portfolio,
            symbol,
            bid_prices[symbol],
            timestamp
        )

    return False
