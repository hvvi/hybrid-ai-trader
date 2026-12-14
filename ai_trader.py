import json
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from strategy import ASSETS, analyze_asset


GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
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

    system_prompt = (
        "You are a cautious paper-trading market analyst. "
        "Analyze only the supplied market data. "
        "Do not invent news, prices, or indicators. "
        "You manage a simulated portfolio with $100 initial capital. "
        "Allowed actions: BUY, SELL, HOLD. "
        "BUY means a potential long position. "
        "SELL means closing an existing long position, not shorting. "
        "Prefer HOLD when evidence is weak or contradictory. "
        "Return one decision per asset. "
        "Respond with valid JSON only."
    )

    user_prompt = {
        "task": "Analyze the market and suggest paper-trading actions",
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

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": json.dumps(user_prompt)
            }
        ],
        "temperature": 0.2,
        "max_completion_tokens": 1500,
        "response_format": {
            "type": "json_object"
        }
    }

    request = Request(
        GROQ_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urlopen(request, timeout=60) as response:
            result = json.load(response)

        except HTTPError as error:
        try:
            error_data = json.loads(
                error.read().decode("utf-8")
            )

            details = error_data.get("error", {})

            error_type = details.get("type", "unknown")
            error_code = details.get("code", "unknown")
            error_message = details.get("message", "No details")

        except (ValueError, UnicodeDecodeError, AttributeError):
            error_type = "unknown"
            error_code = "unknown"
            error_message = "Unable to parse API error"

        # Avoid exposing credentials or arbitrary response text.
        print(f"Groq HTTP status: {error.code}")
        print(f"Groq error type: {error_type}")
        print(f"Groq error code: {error_code}")

        if error_code in {
            "model_permission_blocked_org",
            "model_permission_blocked_project"
        }:
            print("The selected model is blocked by permissions")

        raise RuntimeError(
            f"Groq API request failed: HTTP {error.code}"
        ) from error

    except URLError as error:
        raise RuntimeError(
            "Groq API connection failed"
        ) from error

    content = result["choices"][0]["message"]["content"]

    if not content:
        raise ValueError("Groq returned empty content")

    return json.loads(content)


def validate_decisions(response, market_data):
    if not isinstance(response, dict):
        raise ValueError("AI response must be an object")

    decisions = response.get("decisions")

    if not isinstance(decisions, list):
        raise ValueError("Missing decisions list")

    expected = {item["symbol"] for item in market_data}
    received = set()

    validated = []

    for item in decisions:
        if not isinstance(item, dict):
            raise ValueError("Invalid decision")

        symbol = item.get("symbol")
        action = item.get("action")
        confidence = item.get("confidence")
        reason = item.get("reason")

        if symbol not in expected or symbol in received:
            raise ValueError("Invalid or duplicate symbol")

        if action not in VALID_ACTIONS:
            raise ValueError("Invalid action")

        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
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
        raise ValueError("AI did not analyze all assets")

    return validated


def main():
    print("AI TRADER - GROQ")
    print("Time:", datetime.now(timezone.utc).isoformat())
    print("Model:", MODEL)
    print("-" * 60)

    market_data = get_market_data()

    print("Market data loaded:", len(market_data), "assets")

    response = ask_groq(market_data)
    decisions = validate_decisions(response, market_data)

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
