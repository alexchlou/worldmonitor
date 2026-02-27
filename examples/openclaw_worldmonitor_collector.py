#!/usr/bin/env python3
"""Minimal WorldMonitor RPC collector for OpenClaw-like workers.

Usage:
  python examples/openclaw_worldmonitor_collector.py \
    --rpc conflict/v1/list-conflict-events \
    --interval 60 \
    --time-range 24h

Optional auth:
  export WORLDMONITOR_KEY=your_key
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

BASE_URL = "https://worldmonitor.app/api"


@dataclass
class CollectorConfig:
    rpc: str
    interval_s: int
    time_range: str
    max_retries: int
    timeout_s: int
    key: str | None


def build_payload(cfg: CollectorConfig, since_ms: int | None) -> dict[str, Any]:
    payload: dict[str, Any] = {"timeRange": cfg.time_range}
    if since_ms is not None:
        payload["sinceMs"] = since_ms
    return payload


def call_rpc(cfg: CollectorConfig, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{BASE_URL}/{cfg.rpc.strip('/')}"
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if cfg.key:
        headers["X-WorldMonitor-Key"] = cfg.key

    req = urllib.request.Request(url=url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=cfg.timeout_s) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def run(cfg: CollectorConfig) -> int:
    cursor_ms: int | None = None
    print(f"[collector] start rpc={cfg.rpc} interval={cfg.interval_s}s timeRange={cfg.time_range}")

    while True:
        payload = build_payload(cfg, cursor_ms)

        for attempt in range(cfg.max_retries + 1):
            try:
                result = call_rpc(cfg, payload)
                print(json.dumps({"ok": True, "rpc": cfg.rpc, "payload": payload, "result": result}, ensure_ascii=False))
                cursor_ms = int(time.time() * 1000)
                break
            except urllib.error.HTTPError as e:
                status = e.code
                if status in (401, 403):
                    print(f"[collector] auth/origin rejected status={status}; check key/origin policy", file=sys.stderr)
                    return 2
                if status == 429:
                    retry_after = int(e.headers.get("Retry-After", "5"))
                    print(f"[collector] rate limited (429), sleeping {retry_after}s", file=sys.stderr)
                    time.sleep(retry_after)
                    continue
                if 500 <= status < 600 and attempt < cfg.max_retries:
                    backoff = min(30, 2 ** attempt) + random.random()
                    print(f"[collector] server error {status}, retry in {backoff:.1f}s", file=sys.stderr)
                    time.sleep(backoff)
                    continue
                print(f"[collector] http error status={status}", file=sys.stderr)
                break
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < cfg.max_retries:
                    backoff = min(30, 2 ** attempt) + random.random()
                    print(f"[collector] network error={e}; retry in {backoff:.1f}s", file=sys.stderr)
                    time.sleep(backoff)
                    continue
                print(f"[collector] network failed after retries: {e}", file=sys.stderr)

        time.sleep(cfg.interval_s)


def parse_args() -> CollectorConfig:
    parser = argparse.ArgumentParser(description="Collect WorldMonitor RPC data in a polling loop")
    parser.add_argument("--rpc", required=True, help="RPC path under /api, e.g. conflict/v1/list-conflict-events")
    parser.add_argument("--interval", type=int, default=60, help="Polling interval in seconds")
    parser.add_argument("--time-range", default="24h", help="timeRange payload value: 1h,6h,24h,48h,7d,all")
    parser.add_argument("--max-retries", type=int, default=3, help="Retries per poll")
    parser.add_argument("--timeout", type=int, default=20, help="HTTP timeout seconds")
    args = parser.parse_args()

    return CollectorConfig(
        rpc=args.rpc,
        interval_s=args.interval,
        time_range=args.time_range,
        max_retries=args.max_retries,
        timeout_s=args.timeout,
        key=os.getenv("WORLDMONITOR_KEY"),
    )


if __name__ == "__main__":
    raise SystemExit(run(parse_args()))
