#!/usr/bin/env python3
"""auto_cycle — the deterministic heartbeat (launchd-driven, zero tokens).

Runs every ~45 min via launchd. Each beat:
  1. seed the PLAN if it's empty (first run),
  2. IMPROVE: scrape our best alphas, breed genetic variants, enqueue to backlog_submitter,
  3. DRAIN: simulate the backlog at the BRAIN 3-wide cap (bounded by daily quota),
  4. TRACK OS: refresh out-of-sample stats for our ACTIVE/submitted alphas.

This is the exploitation engine — it compounds what already works and keeps the backlog
warm even when no Claude session is open. The /loop (Orin) handles exploration + submission
decisions. Never submits anything.

    python scripts/auto_cycle.py [--max-sims 30] [--no-improve] [--no-os]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from brain.client import BrainClient
from brain.plan import Plan
from brain.improve import improve
from brain.runner import drain_once
from brain.ostrack import OSTracker


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-sims", type=int, default=30, help="cap sims drained this beat")
    ap.add_argument("--no-improve", action="store_true")
    ap.add_argument("--no-os", action="store_true")
    args = ap.parse_args()

    report = {}
    plan = Plan()
    if plan.seed_if_empty():
        report["plan"] = "seeded opening strategies"
    report["plan_open"] = plan.open_count()
    report["plan_needs_refill"] = plan.needs_refill()

    client = BrainClient()

    if not args.no_improve:
        report["improve"] = improve(client)

    report["drain"] = drain_once(max_rows=args.max_sims)

    if not args.no_os:
        ost = OSTracker()
        report["os"] = ost.snapshot(client)
        ost.close()

    print(json.dumps(report, indent=2, default=str))
    # a refill flag the /loop watches: when true, Orin should add PLAN directions next cycle
    if report["plan_needs_refill"]:
        print("\n[auto_cycle] PLAN is low — Orin should add new strategy directions next loop.")


if __name__ == "__main__":
    main()
