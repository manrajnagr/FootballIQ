"""Opt-in snapshot reads use the SDK default credential chain."""

import json

import boto3


def read_s3_snapshot(bucket: str, league_id: str, region: str, season: int) -> dict:
    obj = boto3.client("s3", region_name=region).get_object(
        Bucket=bucket, Key=f"latest/{league_id}.json"
    )
    snapshot = json.loads(obj["Body"].read())
    if snapshot.get("season") != season or not snapshot.get("fixtures"):
        raise ValueError("Unusable snapshot")
    return snapshot
