import json
from pathlib import Path
from datetime import datetime, timezone
from html import escape
from market_data import ASSETS, get_quote
from execution import get_equity, get_exposure

STATE = Path("portfolios.json")
OUTPUT = Path("dashboard.html")


def main():
    portfolios = json.loads(STATE.read_text(encoding="utf-8"))
    symbols = set(ASSETS)
    for portfolio in portfolios.values():
        symbols.update(portfolio["positions"])
    quotes = {symbol: get_quote(symbol) for symbol in sorted(symbols)}
    bids = {symbol: quote["bid"] for symbol, quote in quotes.items()}
    now = datetime.now(timezone.utc).isoformat()
    cards = []
    for name, portfolio in portfolios.items():
        equity = get_equity(portfolio, bids)
        exposure = get_exposure(portfolio, bids)
        peak = max(portfolio.get("peak_equity", 100), equity)
        drawdown = 100 * (peak - equity) / peak if peak else 0
        portfolio.setdefault("equity_history", [])
        history = portfolio["equity_history"]
        if not history or history[-1]["time"] != now:
            history.append({"time": now, "equity": round(equity, 6)})
        history[:] = history[-500:]
        values = [point["equity"] for point in history[-120:]]
        low, high = min(values), max(values)
        span = max(high - low, 0.01)
        points = " ".join(
            f"{10 + i * 300 / max(len(values)-1, 1):.1f},{90 - (v-low)/span*70:.1f}"
            for i, v in enumerate(values)
        )
        chart = (f"<svg viewBox='0 0 320 105' role='img' aria-label='Equity history'>"
                 f"<polyline fill='none' stroke='#7fe1c5' stroke-width='2.5' points='{points}'/>"
                 f"</svg>")
        status = "HALTED" if portfolio.get("trading_halted") else "ACTIVE"
        positions = ", ".join(escape(x) for x in portfolio["positions"]) or "None"
        cards.append(f"<article><h2>{escape(name)}</h2><div class='value'>${equity:,.2f}</div>"
                     f"<p>Cash ${portfolio['cash']:,.2f} · Return {(equity/100-1)*100:+.2f}%</p>"
                     f"<p>Exposure {100*exposure/equity if equity else 0:.2f}% · Drawdown {drawdown:.2f}%</p>"
                     f"<p>Positions: {positions}</p><p>Status: <b>{status}</b></p>"
                     f"<p>Trades: {len(portfolio['trades'])}</p>{chart}</article>")
    STATE.write_text(json.dumps(portfolios, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUTPUT.write_text("""<!doctype html><html lang='en'><meta charset='utf-8'>
<meta name='viewport' content='width=device-width,initial-scale=1'><title>Hybrid Trader</title>
<style>body{font:16px system-ui;background:#101827;color:#eaf1fa;margin:0;padding:28px}h1{font-size:28px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px;max-width:1050px}article{border:1px solid #33435b;background:#1b2940;border-radius:16px;padding:22px}.value{font-size:38px;font-weight:750;color:#7fe1c5}p{line-height:1.6;color:#c4d3e5}small{color:#9fb0c7}</style>
<h1>Hybrid AI Trader · Paper trading</h1><small>Last quote snapshot: """ + escape(now) + """ UTC · Simulated balances, not live brokerage results</small><main>""" + "".join(cards) + "</main></html>", encoding="utf-8")
    print("Dashboard updated")


if __name__ == "__main__":
    main()
