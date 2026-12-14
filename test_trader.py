from trader import (
    execute_buy,
    execute_sell,
    get_equity,
    get_exposure
)

portfolio = {
    "cash": 100.0,
    "positions": {},
    "trades": []
}

# Synthetic market quotes
quotes = {
    "BTC-USD": {"bid": 49990.0, "ask": 50000.0},
    "ETH-USD": {"bid": 1999.0, "ask": 2000.0},
    "SOL-USD": {"bid": 99.0, "ask": 100.0}
}

bid_prices = {
    symbol: quote["bid"]
    for symbol, quote in quotes.items()
}

print("TEST 1: BUY AT ASK")

equity = get_equity(portfolio, bid_prices)

assert execute_buy(
    portfolio,
    "BTC-USD",
    quotes["BTC-USD"]["ask"],
    "TEST",
    equity,
    prices=bid_prices
)

assert portfolio["positions"]["BTC-USD"]["entry_price"] == 50000.0
assert abs(portfolio["cash"] - 74.975) < 0.000001

print("BUY AT ASK: OK")


print("\nTEST 2: SECOND POSITION")

equity = get_equity(portfolio, bid_prices)

assert execute_buy(
    portfolio,
    "ETH-USD",
    quotes["ETH-USD"]["ask"],
    "TEST",
    equity,
    prices=bid_prices
)

print("SECOND POSITION: OK")


print("\nTEST 3: TOTAL EXPOSURE LIMIT")

equity = get_equity(portfolio, bid_prices)

execute_buy(
    portfolio,
    "SOL-USD",
    quotes["SOL-USD"]["ask"],
    "TEST",
    equity,
    prices=bid_prices
)

exposure = get_exposure(portfolio, bid_prices)
equity = get_equity(portfolio, bid_prices)

assert exposure <= equity * 0.50 + 0.000001

print(f"Exposure: {exposure / equity * 100:.2f}%")
print("EXPOSURE LIMIT: OK")


print("\nTEST 4: SELL AT BID")

btc_quantity = portfolio["positions"]["BTC-USD"]["quantity"]
cash_before = portfolio["cash"]

assert execute_sell(
    portfolio,
    "BTC-USD",
    quotes["BTC-USD"]["bid"],
    "TEST"
)

expected_proceeds = (
    btc_quantity
    * quotes["BTC-USD"]["bid"]
    * 0.999
)

assert abs(
    portfolio["cash"] - cash_before - expected_proceeds
) < 0.000001

print("SELL AT BID: OK")


print("\nALL TESTS PASSED")
