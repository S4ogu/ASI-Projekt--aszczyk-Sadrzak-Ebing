"""Smoke test for a running ASI prediction API."""

import argparse
import json
import math
import os
from collections.abc import Mapping
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from sqlalchemy import create_engine, func, select

from asi_project.api.repository import Prediction

SAMPLE_PAYLOAD = {
    "Administrative": 2,
    "Administrative_Duration": 64.0,
    "Informational": 0,
    "Informational_Duration": 0.0,
    "ProductRelated": 30,
    "ProductRelated_Duration": 1200.5,
    "BounceRates": 0.01,
    "ExitRates": 0.03,
    "SpecialDay": 0.0,
    "Month": "Nov",
    "OperatingSystems": 2,
    "Browser": 2,
    "Region": 1,
    "TrafficType": 2,
    "VisitorType": "Returning_Visitor",
    "Weekend": False,
}


def request_json(
    url: str, *, method: str = "GET", api_key: str | None = None, payload: dict | None = None
) -> dict[str, Any]:
    headers = {"Accept": "application/json"}
    body = None
    if api_key:
        headers["X-API-Key"] = api_key
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")

    request = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read())
    except HTTPError as error:
        response_body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {url} returned HTTP {error.code}: {response_body}") from error
    except URLError as error:
        raise RuntimeError(f"Could not reach {url}: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"{method} {url} returned invalid JSON") from error

    if not isinstance(result, dict):
        raise RuntimeError(f"{method} {url} returned JSON that is not an object")
    return result


def validate_health(
    health: Mapping[str, Any], expected_persistence: str | None = None
) -> tuple[str, str]:
    if health.get("status") != "ok":
        raise RuntimeError(f"API is not healthy: status={health.get('status')!r}")

    model_version = health.get("model_version")
    if not isinstance(model_version, str) or not model_version:
        raise RuntimeError("GET /healthz must return a non-empty model_version")

    persistence = health.get("persistence")
    if not isinstance(persistence, str) or persistence not in {"sql", "disabled"}:
        raise RuntimeError(f"Unexpected persistence mode in /healthz: {persistence!r}")
    if expected_persistence and persistence != expected_persistence:
        raise RuntimeError(f"Expected persistence={expected_persistence!r}, got {persistence!r}")
    return model_version, persistence


def validate_prediction(prediction: Mapping[str, Any], expected_model_version: str) -> None:
    label = prediction.get("label")
    if type(label) is not int or label not in {0, 1}:
        raise RuntimeError(f"Invalid prediction label: {label!r}")

    probability = prediction.get("probability")
    if (
        isinstance(probability, bool)
        or not isinstance(probability, (int, float))
        or not math.isfinite(probability)
        or not 0 <= probability <= 1
    ):
        raise RuntimeError(f"Invalid prediction probability: {probability!r}")

    model_version = prediction.get("model_version")
    if model_version != expected_model_version:
        raise RuntimeError(
            f"Prediction model_version {model_version!r} does not match "
            f"/healthz model_version {expected_model_version!r}"
        )


def count_predictions(database_url: str) -> int:
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            return connection.scalar(select(func.count()).select_from(Prediction)) or 0
    finally:
        engine.dispose()


def run_smoke_test(
    *, base_url: str, api_key: str, expected_persistence: str | None, database_url: str | None
) -> None:
    base_url = base_url.rstrip("/")
    health = request_json(f"{base_url}/healthz")
    model_version, persistence = validate_health(health, expected_persistence)

    if persistence == "sql" and not database_url:
        raise RuntimeError(
            "Persistence is sql; provide a host-accessible DB URL with "
            "SMOKE_DATABASE_URL or --database-url."
        )

    if persistence == "sql":
        if database_url is None:
            raise RuntimeError("SMOKE_DATABASE_URL is required for sql persistence.")
        previous_count = count_predictions(database_url)
    else:
        previous_count = None

    prediction = request_json(
        f"{base_url}/predict",
        method="POST",
        api_key=api_key,
        payload=SAMPLE_PAYLOAD,
    )
    validate_prediction(prediction, model_version)

    if persistence == "sql":
        if database_url is None or previous_count is None:
            raise RuntimeError("Database count was not initialized for sql persistence.")
        current_count = count_predictions(database_url)
        if current_count != previous_count + 1:
            raise RuntimeError(
                f"Expected one new prediction record: before={previous_count}, "
                f"after={current_count}"
            )
        print(f"PASS: health, persistence=sql, prediction contract, saved record ({current_count})")
    else:
        print("PASS: health, persistence=disabled, prediction contract")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default=os.getenv("API_BASE_URL", "http://localhost:8080"),
        help="Base URL of the running API (default: API_BASE_URL or localhost:8080)",
    )
    parser.add_argument(
        "--expected-persistence",
        choices=("sql", "disabled"),
        default=os.getenv("SMOKE_PERSISTENCE"),
        help="Optional expected persistence mode (default: SMOKE_PERSISTENCE)",
    )
    parser.add_argument(
        "--database-url",
        default=os.getenv("SMOKE_DATABASE_URL"),
        help="Host-accessible SQLAlchemy URL; required when the API reports sql persistence",
    )
    args = parser.parse_args()

    api_key = os.getenv("API_KEY")
    if not api_key:
        parser.error("Set API_KEY in the environment.")

    try:
        run_smoke_test(
            base_url=args.base_url,
            api_key=api_key,
            expected_persistence=args.expected_persistence,
            database_url=args.database_url,
        )
    except RuntimeError as error:
        parser.exit(status=1, message=f"FAIL: {error}\n")


if __name__ == "__main__":
    main()
