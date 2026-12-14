import json
from pathlib import Path
from datetime import datetime, timezone

STATE_FILE = Path("portfolios.json")
INITIAL_BALANCE = 100.0


def new_portfolio():
    return {
        "cash": INITIAL_BALANCE,
        "positions": {},
        "trades": [],
        "created_at": datetime.now(timezone.utc).isoformat()
    }


def load_portfolios():
    if STATE_FILE.exists():
        with STATE_FILE.open("r", encoding="utf-8") as file:
            return json.load(file)

    return {
        "AI Trader": new_portfolio(),
        "Algorithmic Trader": new_portfolio()
    }


def save_portfolios(portfolios):
    with STATE_FILE.open("w", encoding="utf-8") as file:
        json.dump(portfolios, file, indent=2)


def main():
    portfolios = load_portfolios()

    for name, portfolio in portfolios.items():
        print(f"{name}: ${portfolio['cash']:.2f}")

    save_portfolios(portfolios)
    print("Portfolio state: OK")


if __name__ == "__main__":
    main()
