"""Shared adapter, with a local sink or a narrowly scoped S3 writer."""

import json
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from src.api import get_league_snapshot
from src.config import LEAGUES


def refresh(
    league: str, season: int, token: str, write: Callable, fetch: Callable = get_league_snapshot
) -> dict:
    if league not in LEAGUES or not LEAGUES[league]["code"] or not 2000 <= season <= 2100:
        raise ValueError("Unsupported competition or season")
    spec = dict(LEAGUES[league], season=season)
    data = fetch(spec, token)
    if not data.get("fixtures") or not data.get("standings") or data.get("season") != season:
        raise ValueError("Refusing incomplete refresh")
    data["collected_at_utc"] = datetime.now(UTC).isoformat()
    key = f"latest/{spec['id']}.json"
    write(key, json.dumps(data, allow_nan=False).encode())
    result = {"event": "refresh", "league": league, "key": key, "fixtures": len(data["fixtures"])}
    print(json.dumps(result))
    return result


def local_writer(root: Path) -> Callable:
    def write(key: str, body: bytes):
        file = root / key
        file.parent.mkdir(exist_ok=True, parents=True)
        tmp = file.with_suffix(".tmp")
        tmp.write_bytes(body)
        tmp.replace(file)

    return write


def lambda_handler(event, context):
    import boto3

    try:
        s3 = boto3.client("s3")

        def write(key, body):
            s3.put_object(
                Bucket=os.environ["S3_BUCKET"], Key=key, Body=body, ContentType="application/json"
            )

        return refresh(
            event["league"], int(os.environ["FIQ_SEASON"]), os.environ["FOOTBALL_DATA_TOKEN"], write
        )
    except Exception as exc:
        print(json.dumps({"event": "refresh_failed", "error": type(exc).__name__}))
        raise RuntimeError("Snapshot refresh failed") from None


if __name__ == "__main__":
    refresh(
        "Premier League",
        int(os.getenv("FIQ_SEASON", "2026")),
        os.environ["FOOTBALL_DATA_TOKEN"],
        local_writer(Path(".local")),
    )
