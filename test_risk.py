from risk_manager import enforce_risk


portfolio = {
    "cash": 20.0,
    "positions": {
        "BTC-USD": {
            "quantity": 0.002,
            "entry_price": 40000.0,
            "entry_fee": 0.08,
            "opened_at": "TEST"
        }
    },
    "trades": [],
    "peak_equity": 120.0
}

bid_prices = {
    "BTC-USD": 41000.0
}

print("TEST 1: DRAWDOWN LIMIT")

allowed = enforce_risk(
    portfolio,
    bid_prices
)

assert allowed is False
assert portfolio["trading_halted"] is True
assert len(portfolio["positions"]) == 0

print("DRAWDOWN PROTECTION: OK")


print("\nTEST 2: PERMANENT HALT")

allowed = enforce_risk(
    portfolio,
    bid_prices
)

assert allowed is False
assert portfolio["trading_halted"] is True

print("PERMANENT HALT: OK")

print("\nALL RISK TESTS PASSED")
