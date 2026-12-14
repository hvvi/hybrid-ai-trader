import json
import math
import os

from datetime import datetime, timezone

from groq import (
    Groq,
    APIStatusError,
    APIConnectionError,
    APITimeoutError
)

from strategy import ASSETS, analyze_asset
from market_data import get_quote
from portfolio import load_portfolios, save_portfolios

from execution import (
    execute_buy,
    execute_sell,
    get_equity,
    get_exposure,
    MAX_POSITION_PERCENT,
    MAX_TOTAL_EXPOSURE,
    FEE_RATE
)


MODEL = "openai/gpt-oss-120b"
PORTFOLIO_NAME = "AI Trader"

INITIAL_BALANCE = 100.0

VALID_ACTIONS = {"BUY", "SELL", "HOLD"}

BUY_CONFIDENCE_THRESHOLD = 0.65
SELL_CONFIDENCE_THRESHOLD = 0.60


def get_market_data():
    results = []

    for symbol in ASSETS:
        result = analyze_asset(symbol)

        results.append({
            "symbol": result["symbol"],
            "price": result["price"],
            "momentum_24h": result["momentum_24h"],
            "ema_fast": result["ema_fast"],
            "ema_slow": result["ema_slow"],
            "candle_time": result["candle_time"]
        })

    return results


def get_candle_time(market_data):
    candle_times = {
        item["candle_time"]
        for item in market_data
    }

    if len(candle_times) != 1:
        raise ValueError(
            "Market candles are not synchronized"
        )

    return candle_times.pop()


def get_market_quotes():
    quotes = {}

    for symbol in ASSETS:
        quote = get_quote(symbol)

        quotes[symbol] = quote

        print(
            f"{symbol}: "
            f"BID=${quote['bid']:.4f} "
            f"ASK=${quote['ask']:.4f} "
            f"Spread={quote['spread_percent']:.4f}%"
        )

    return quotes


def ask_groq(market_data, portfolio):
    api_key = os.environ.get("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing")

    client = Groq(
        api_key=api_key,
        timeout=60.0,
        max_retries=0
    )

    system_prompt = (
        "You are an autonomous paper-trading analyst. "
        "Analyze only the supplied market data. "
        "Do not invent news, prices or indicators. "

        "Return BUY, SELL or HOLD for each asset. "
        "BUY opens a long position. "
        "SELL closes an existing position. "
        "Never use leverage or short selling. "

        "Fractional trading is allowed for all assets. "
        "Position limits are in USD, not whole units. "
        "Never reject BUY based on unit price. "
        "Fractional trading is allowed for all assets. "
        "The $25 position limit is in USD, not whole units; never reject BUY based on unit price. "

        "Consider momentum, EMA trends, holdings and cash. "
        "Prefer HOLD when evidence is weak. "

        "Return exactly one decision per asset. "
        "Each decision requires symbol, action, "
        "confidence and reason. "

        "Confidence must be between 0 and 1. "
        "Return valid JSON with a decisions array only."
    )

    user_prompt = {
        "task": "Evaluate paper-trading opportunities",
        "market_data": market_data,
        "portfolio": {
            "cash": portfolio["cash"],
            "positions": portfolio["positions"]
        },
        "risk_limits": {
            "max_position_percent": MAX_POSITION_PERCENT * 100,
            "max_total_exposure_percent": MAX_TOTAL_EXPOSURE * 100,
            "fee_percent": FEE_RATE * 100,
            "leverage": False,
            "short_selling": False
        },
        "required_output": {
            "decisions": [
                {
                    "symbol": "BTC-USD",
                    "action": "HOLD",
                    "confidence": 0.5,
                    "reason": "Brief explanation"
                }
            ]
        }
    }

    print("Sending request to Groq...")

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": json.dumps(user_prompt)
                }
            ],
            temperature=0.2,
            max_completion_tokens=1500,
            response_format={
                "type": "json_object"
            }
        )

    except APIStatusError as error:
        print(f"Groq HTTP status: {error.status_code}")

        try:
            error_data = error.response.json()

            if isinstance(error_data, dict):
                details = error_data.get("error", {})

                if isinstance(details, dict):
                    print(
                        "Groq error type:",
                        details.get("type", "unknown")
                    )

                    print(
                        "Groq error code:",
                        details.get("code", "unknown")
                    )

        except (ValueError, AttributeError):
            print("Groq returned a non-JSON error")

        raise RuntimeError(
            f"Groq API failed: HTTP {error.status_code}"
        ) from None

    except (APIConnectionError, APITimeoutError):
        raise RuntimeError(
            "Groq connection failed or timed out"
        ) from None

    if not response.choices:
        raise ValueError("Groq returned no choices")

    content = response.choices[0].message.content

    if not content:
        raise ValueError("Groq returned empty content")

    try:
        return json.loads(content)

    except json.JSONDecodeError:
        raise ValueError(
            "Groq returned invalid JSON"
        ) from None


def validate_decisions(response, market_data):
    if not isinstance(response, dict):
        raise ValueError("AI response must be an object")

    decisions = response.get("decisions")

    if not isinstance(decisions, list):
        raise ValueError("Missing decisions list")

    expected = {
        item["symbol"]
        for item in market_data
    }

    received = set()
    validated = []

    for item in decisions:
        if not isinstance(item, dict):
            raise ValueError("Invalid decision object")

        symbol = item.get("symbol")
        action = item.get("action")
        confidence = item.get("confidence")
        reason = item.get("reason")

        if symbol not in expected:
            raise ValueError("Unknown asset symbol")

        if symbol in received:
            raise ValueError("Duplicate asset symbol")

        if action not in VALID_ACTIONS:
            raise ValueError("Invalid trading action")

        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence)
            or not 0 <= confidence <= 1
        ):
            raise ValueError("Invalid confidence")

        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Invalid reason")

        received.add(symbol)

        validated.append({
            "symbol": symbol,
            "action": action,
            "confidence": round(confidence, 2),
            "reason": reason.strip()[:300]
        })

    if received != expected:
        raise ValueError(
            "AI did not analyze all assets"
        )

    return validated


def execute_ai_decisions(
    portfolio,
    decisions,
    market_data,
    quotes
):
    timestamp = datetime.now(timezone.utc).isoformat()

    candle_time = get_candle_time(market_data)

    if portfolio.get("last_processed_candle") == candle_time:
        print("Candle already processed")
        return False

    bid_prices = {
        symbol: quote["bid"]
        for symbol, quote in quotes.items()
    }

    equity_before = get_equity(
        portfolio,
        bid_prices
    )

    print("-" * 60)
    print(f"Starting equity: ${equity_before:.2f}")

    # Step 1: Close existing positions at BID.
    for decision in decisions:
        symbol = decision["symbol"]

        if (
            decision["action"] == "SELL"
            and decision["confidence"] >= SELL_CONFIDENCE_THRESHOLD
            and symbol in portfolio["positions"]
        ):
            execute_sell(
                portfolio,
                symbol,
                quotes[symbol]["bid"],
                timestamp
            )

    # Step 2: Select the strongest eligible BUY.
    candidates = [
        decision
        for decision in decisions
        if decision["action"] == "BUY"
        and decision["confidence"] >= BUY_CONFIDENCE_THRESHOLD
        and decision["symbol"] not in portfolio["positions"]
    ]

    candidates.sort(
        key=lambda item: item["confidence"],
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
        print("No eligible BUY opportunities")

    portfolio["last_processed_candle"] = candle_time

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

    print("-" * 60)

    print(f"Cash: ${portfolio['cash']:.2f}")
    print(f"Equity: ${equity_after:.2f}")
    print(f"Total P/L: ${profit:+.2f}")
    print(f"Return: {profit_percent:+.2f}%")
    print(f"Exposure: {exposure_percent:.2f}%")
    print(f"Open positions: {len(portfolio['positions'])}")

    return True


def main():
    print("AI TRADER - GROQ")
    print(
        "Time:",
        datetime.now(timezone.utc).isoformat()
    )
    print("Model:", MODEL)
    print("-" * 60)

    portfolios = load_portfolios()
    portfolio = portfolios[PORTFOLIO_NAME]

    # Analyze historical market data.
    market_data = get_market_data()

    print(
        "Market data loaded:",
        len(market_data),
        "assets"
    )

    candle_time = get_candle_time(market_data)

    # Avoid unnecessary AI requests.
    if portfolio.get("last_processed_candle") == candle_time:
        print("Candle already processed")
        print("Groq request skipped")
        print("AI analysis status: OK")
        return

    # Fetch current BID/ASK quotes before requesting AI.
    quotes = get_market_quotes()

    # Request AI decisions.
    response = ask_groq(
        market_data,
        portfolio
    )

    decisions = validate_decisions(
        response,
        market_data
    )

    print("-" * 60)

    for decision in decisions:
        print(f"\nAsset: {decision['symbol']}")
        print(f"Action: {decision['action']}")
        print(f"Confidence: {decision['confidence']:.2f}")
        print(f"Reason: {decision['reason']}")

    # Record AI decisions.
    portfolio.setdefault("ai_decisions", [])

    portfolio["ai_decisions"].append({
        "time": datetime.now(timezone.utc).isoformat(),
        "model": MODEL,
        "candle_time": candle_time,
        "decisions": decisions
    })

    # Execute virtual trades.
    changed = execute_ai_decisions(
        portfolio,
        decisions,
        market_data,
        quotes
    )

    # Persist portfolio state.
    save_portfolios(portfolios)

    print("-" * 60)
    print("AI analysis status: OK")
    print("Portfolio processed:", changed)


if __name__ == "__main__":
    main()
