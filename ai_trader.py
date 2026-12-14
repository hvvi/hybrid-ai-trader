import json
import math
import os
from datetime import datetime, timezone

from groq import Groq, APIStatusError, APIConnectionError, APITimeoutError

from strategy import ASSETS, analyze_asset


MODEL = "openai/gpt-oss-120b"

VALID_ACTIONS = {"BUY", "SELL", "HOLD"}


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
            "technical_signal": result["signal"],
            "candle_time": result["candle_time"]
        })

    return results


def ask_groq(market_data):
    api_key = os.environ.get("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing")

    client = Groq(
        api_key=api_key,
        timeout=60.0,
        max_retries=0
    )

    system_prompt = (
        "You are a cautious paper-trading market analyst. "
        "Analyze only the supplied market data. "
        "Do not invent news, prices, or indicators. "
        "You manage a simulated portfolio with $100 initial capital. "
        "Allowed actions: BUY, SELL, HOLD. "
        "BUY means a potential long position. "
        "SELL means closing an existing long position, not shorting. "
        "Prefer HOLD when evidence is weak or contradictory. "
        "Return exactly one decision per asset. "
        "Each decision must contain symbol, action, confidence, reason. "
        "Confidence must be a number between 0 and 1. "
        "Return a JSON object with a decisions array. "
        "Do not include Markdown formatting."
    )

    user_prompt = {
        "task": "Analyze market data and suggest paper-trading actions",
        "market_data": market_data,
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

            if not isinstance(error_data, dict):
                error_data = {}

            details = error_data.get("error", {})

            if not isinstance(details, dict):
                details = {}

            error_type = details.get("type", "unknown")
            error_code = details.get("code", "unknown")

            print(f"Groq error type: {error_type}")
            print(f"Groq error code: {error_code}")

            if error_code in {
                "model_permission_blocked_org",
                "model_permission_blocked_project"
            }:
                print("The selected model is blocked by permissions")

        except (ValueError, AttributeError):
            print("Groq returned a non-JSON error response")

        raise RuntimeError(
            f"Groq API request failed: HTTP {error.status_code}"
        ) from None

    except (APIConnectionError, APITimeoutError) as error:
        raise RuntimeError(
            "Groq connection failed or timed out"
        ) from None

    if not response.choices:
        raise ValueError("Groq returned no choices")

    content = response.choices[0].message.content

    if not content:
        raise ValueError("Groq returned empty content")

    try:
        result = json.loads(content)

    except json.JSONDecodeError:
        raise ValueError(
            "Groq returned invalid JSON"
        ) from None

    return result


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
            raise ValueError("Invalid confidence value")

        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Invalid decision reason")

        received.add(symbol)

        validated.append({
            "symbol": symbol,
            "action": action,
            "confidence": round(confidence, 2),
            "reason": reason.strip()[:300]
        })

    if received != expected:
        raise ValueError(
            "AI did not analyze all required assets"
        )

    return validated


def main():
    print("AI TRADER - GROQ")
    print(
        "Time:",
        datetime.now(timezone.utc).isoformat()
    )
    print("Model:", MODEL)
    print("-" * 60)

    market_data = get_market_data()

    print(
        "Market data loaded:",
        len(market_data),
        "assets"
    )

    response = ask_groq(market_data)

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

    print("\nAI analysis status: OK")
    print("Paper trades executed: 0")


if __name__ == "__main__":
    main()
