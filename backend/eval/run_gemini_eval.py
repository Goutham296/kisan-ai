"""Live Gemini API Evaluation Runner for Kisan AI.

Strictly evaluates the 22 cases in gemini-evaluation-cases.json against the LIVE Gemini API.
If GEMINI_API_KEY is not configured, reports BLOCKED cleanly and NEVER substitutes mock outputs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.repositories.base import DEFAULT_PILOT_INVENTORY, DEFAULT_PILOT_PROFILE  # noqa: E402
from app.repositories.sqlite_repo import SQLiteShopRepository  # noqa: E402
from app.services.gemini_service import GeminiVoiceParser  # noqa: E402
from app.services.shop_service import ShopService  # noqa: E402


def main() -> int:
    settings = get_settings()
    cases_path = ROOT_DIR / "gemini-evaluation-cases.json"
    dataset = json.loads(cases_path.read_text(encoding="utf-8"))
    cases = dataset["cases"]

    if not settings.gemini_api_key.strip():
        print(
            json.dumps(
                {
                    "status": "BLOCKED",
                    "reason": "GEMINI_API_KEY is not configured. Live evaluation requires an authorized Gemini API key.",
                    "total_cases_prepared": len(cases),
                    "live_cases_executed": 0,
                    "model_configured": settings.gemini_model,
                },
                indent=2,
            )
        )
        return 2

    parser = GeminiVoiceParser(api_key=settings.gemini_api_key, model=settings.gemini_model)
    repo = SQLiteShopRepository(db_path=":memory:")
    repo.seed_if_empty()
    shop_service = ShopService(repo=repo)

    results = []
    passed = 0

    for case in cases:
        try:
            parsed, latency_ms = parser.parse_text(
                case["input_text"],
                DEFAULT_PILOT_PROFILE,
                DEFAULT_PILOT_INVENTORY,
            )
            enriched = shop_service.enrich_proposal(parsed, latency_ms, settings.gemini_model)
            expected = case["expected"]
            ok = True
            reasons = []

            if "intent" in expected and parsed.intent != expected["intent"]:
                ok = False
                reasons.append(f"intent={parsed.intent} != {expected['intent']}")
            if "needs_clarification" in expected and parsed.needs_clarification != expected["needs_clarification"]:
                ok = False
                reasons.append(
                    f"needs_clarification={parsed.needs_clarification} != {expected['needs_clarification']}"
                )
            if "skus" in expected:
                actual_skus = [item.sku for item in parsed.items]
                for sku in expected["skus"]:
                    if sku not in actual_skus:
                        ok = False
                        reasons.append(f"missing sku {sku} in {actual_skus}")

            if ok:
                passed += 1
            results.append(
                {
                    "id": case["id"],
                    "category": case["category"],
                    "passed": ok,
                    "latency_ms": latency_ms,
                    "reasons": reasons,
                    "parsed_intent": parsed.intent,
                    "parsed_skus": [i.sku for i in parsed.items],
                    "warnings": enriched.stock_warnings,
                }
            )
        except Exception as exc:
            results.append(
                {
                    "id": case["id"],
                    "category": case["category"],
                    "passed": False,
                    "error": str(exc),
                }
            )

    summary = {
        "status": "COMPLETED",
        "model": settings.gemini_model,
        "total_cases": len(cases),
        "passed": passed,
        "score_pct": round((passed / len(cases)) * 100.0, 1),
        "results": results,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
