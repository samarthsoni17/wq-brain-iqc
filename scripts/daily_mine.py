#!/usr/bin/env python3
"""Daily automated mining run — safe for scheduling (cron / launchd / Claude routine).

Rotates through your live datasets one per day, mines a bounded batch, persists
results, and writes a digest of the day's survivors to ``data/digests/``. It NEVER
submits — submission stays a human decision. Run it once per day off-peak.

    python scripts/daily_mine.py            # mine today's dataset
    python scripts/daily_mine.py --dataset pv1 --max 40

Concurrency stays at the conservative default (config.MAX_CONCURRENT_SIMS) and every
poll honours the server's Retry-After header, so this is gentle on the platform.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from brain.client import BrainClient
from brain.config import SimSettings, LIVE_DATASETS
from brain.mining import mine, fields_from_dataset
from brain.store import AlphaStore

DIGEST_DIR = Path(__file__).resolve().parent.parent / "data" / "digests"


def pick_dataset_for_today() -> str:
    """Deterministic daily rotation through the live datasets (no RNG)."""
    day_index = dt.date.today().toordinal()
    return LIVE_DATASETS[day_index % len(LIVE_DATASETS)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=None)
    ap.add_argument("--region", default="USA")
    ap.add_argument("--delay", type=int, default=1)
    ap.add_argument("--universe", default="TOP3000")
    ap.add_argument("--neutralization", default="SUBINDUSTRY")
    ap.add_argument("--fields", type=int, default=12)
    ap.add_argument("--max", type=int, default=60)
    args = ap.parse_args()

    dataset = args.dataset or pick_dataset_for_today()
    today = dt.date.today().isoformat()
    print(f"[{today}] daily mine on dataset={dataset} region={args.region}")

    client = BrainClient()
    store = AlphaStore()
    settings = SimSettings(region=args.region, delay=args.delay,
                           universe=args.universe, neutralization=args.neutralization)

    fields = fields_from_dataset(client, dataset, region=args.region,
                                 delay=args.delay, universe=args.universe,
                                 max_fields=args.fields)
    if not fields:
        print(f"No simulatable fields in {dataset}; nothing to do.")
        return

    summary = mine(client, store, fields, settings=settings, max_candidates=args.max)
    summary.update({"date": today, "dataset": dataset})
    print(json.dumps(summary, indent=2))

    # write digest of the day's queued survivors for human review
    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    survivors = [dict(r) for r in store.survivors(limit=100)]
    digest = DIGEST_DIR / f"{today}.json"
    digest.write_text(json.dumps({"summary": summary, "survivors": survivors}, indent=2, default=str))
    print(f"Digest -> {digest}  ({len(survivors)} queued survivors awaiting review)")
    store.close()


if __name__ == "__main__":
    main()
