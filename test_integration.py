from execution import execute_buy, get_equity
from risk_manager import enforce_risk
p = {"cash": 100., "positions": {}, "trades": []}
prices = {"BTC-USD": 50000.}
assert execute_buy(p, "BTC-USD", 50010., "TEST", get_equity(p, prices), prices=prices)
assert enforce_risk(p, prices)
assert p["peak_equity"] >= 100.
p["peak_equity"] = 120.
assert not enforce_risk(p, {"BTC-USD": 10000.})
assert p["trading_halted"] and not p["positions"]
assert not execute_buy(p, "BTC-USD", 10010., "TEST", get_equity(p, prices), prices=prices)
print("INTEGRATION TESTS PASSED")
