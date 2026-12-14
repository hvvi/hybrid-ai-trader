from trader import execute_buy, execute_sell, get_equity

portfolio = {
    "cash": 100.0,
    "positions": {},
    "trades": []
}

prices = {"BTC-USD": 50000.0}

print("TEST 1: BUY")

equity = get_equity(portfolio, prices)

success = execute_buy(
    portfolio,
    "BTC-USD",
    50000.0,
    "TEST",
    equity
)

assert success
assert len(portfolio["positions"]) == 1
assert len(portfolio["trades"]) == 1
assert abs(portfolio["cash"] - 74.975) < 0.000001

print("BUY: OK")

print("\nTEST 2: SELL")

success = execute_sell(
    portfolio,
    "BTC-USD",
    55000.0,
    "TEST"
)

assert success
assert len(portfolio["positions"]) == 0
assert len(portfolio["trades"]) == 2

expected_cash = 102.4725

assert abs(portfolio["cash"] - expected_cash) < 0.000001

print("SELL: OK")

print("\nTEST 3: FINAL BALANCE")

print(f"Cash: ${portfolio['cash']:.4f}")
print(f"Profit: ${portfolio['cash'] - 100:.4f}")

print("\nALL TESTS PASSED")
