"""Simulation runner — the deterministic engine that drains the backlog at the 3-wide cap.

This is the bottleneck enforcer. It is PURE PYTHON (no LLM, zero tokens). It:
  1. requeues stale claims from a crashed prior run,
  2. claims up to (CAP - inflight) pending rows, highest priority first,
  3. for each: local-validate -> dedup vs store -> simulate -> evaluate gates,
  4. writes IS metrics + checks + verdict back onto the backlog row AND into the alpha store,
  5. respects the daily quota and the platform's concurrent-sim limit.

Run modes:
    python -m brain.runner            # continuous daemon (poll forever)
    python -m brain.runner --once     # single drain pass (ideal for a /loop tick)
    python -m brain.runner --cap 3    # override concurrency (default 3 = BRAIN limit)

Agents enqueue; this drains. They never touch the network — that's the whole point.
"""
from __future__ import annotations

import argparse
import time
from concurrent.futures import ThreadPoolExecutor, FIRST_COMPLETED, wait

from .backlog_submitter import BacklogSubmitter
from .client import BrainClient
from .config import SimSettings
from .quota import QuotaManager
from .store import AlphaStore
from .validator import validate_expression
from . import config


def _process_row(client: BrainClient, row) -> dict:
    """Worker-thread safe: validate -> simulate -> evaluate. NO DB access (SQLite is not
    shareable across threads); the main thread persists results."""
    import json
    expr = row["expression"]
    settings = json.loads(row["settings_json"])

    # local pre-flight (free): invalid expressions never reach BRAIN
    v = validate_expression(expr)
    if not v.ok:
        return {"_skip": "invalid", "errors": v.errors, "expr": expr, "settings": settings}

    res = client.simulate_one(expr, SimSettings(**settings) if isinstance(settings, dict) else settings)
    if not res.ok:
        return {"_error": res.error or "sim failed", "expr": expr, "settings": settings}

    passed, reasons = client.evaluate(res)
    return {"alpha_id": res.alpha_id, "sim_id": res.sim_id, "metrics": res.metrics,
            "checks": res.checks, "grade": res.grade, "passed": passed, "reasons": reasons,
            "expr": expr, "settings": settings}


def drain_once(cap: int = config.SAFE_CONCURRENCY, max_rows: int | None = None) -> dict:
    """One bounded drain pass. Returns a summary. Safe to call repeatedly from /loop."""
    bl = BacklogSubmitter()
    store = AlphaStore()
    quota = QuotaManager()
    client = BrainClient()

    bl.requeue_stale_claims()
    summary = {"simulated": 0, "passed": 0, "skipped": 0, "errors": 0, "quota_blocked": False}
    processed = 0

    with ThreadPoolExecutor(max_workers=cap) as ex:
        inflight = {}
        while True:
            if max_rows is not None and processed >= max_rows:
                break
            if not quota.can_simulate(1):
                summary["quota_blocked"] = True
                break
            import json as _json
            free = cap - len(inflight)
            claimed = bl.claim(free) if free > 0 else []
            for row in claimed:
                # dedup in the MAIN thread (SQLite is single-thread) before dispatch
                if store.already_tested(row["expression"], _json.loads(row["settings_json"])):
                    bl.fail(row["id"], "already_tested", status="skipped")
                    summary["skipped"] += 1
                    continue
                fut = ex.submit(_process_row, client, row)
                inflight[fut] = row
            if not inflight:
                if not claimed:
                    break          # nothing running and backlog drained -> done
                continue           # claimed rows were all dedup-skips; claim more
            done, _ = wait(list(inflight), return_when=FIRST_COMPLETED)
            for fut in done:
                row = inflight.pop(fut)
                processed += 1
                try:
                    out = fut.result()
                except Exception as e:  # noqa: BLE001
                    bl.fail(row["id"], repr(e)); summary["errors"] += 1; continue
                if out.get("_skip"):
                    bl.fail(row["id"], out["_skip"], status="skipped"); summary["skipped"] += 1
                elif out.get("_error"):
                    bl.fail(row["id"], out["_error"]); summary["errors"] += 1
                else:
                    # all DB writes happen here, in the main thread
                    store.record_result(out["expr"], out["settings"], out["alpha_id"],
                                        out["sim_id"], out["metrics"] or {}, out["checks"],
                                        out["grade"], out["passed"],
                                        "queued" if out["passed"] else "tested")
                    bl.complete(row["id"], out["alpha_id"], out["sim_id"], out)
                    quota.record_sim(1)
                    summary["simulated"] += 1
                    summary["passed"] += int(out["passed"])
    summary["pending_remaining"] = bl.pending_count()
    summary["quota_remaining"] = quota.remaining()
    bl.close(); store.close()
    return summary


def daemon(cap: int = config.SAFE_CONCURRENCY, idle_sleep: float = 30.0):
    """Continuous loop. Drains, sleeps when the backlog is empty."""
    print(f"[runner] daemon up — cap={cap}, draining backlog...")
    while True:
        s = drain_once(cap)
        if s["simulated"] or s["skipped"] or s["errors"]:
            print(f"[runner] {s}")
        if s.get("quota_blocked"):
            print("[runner] daily quota reached — sleeping 1h")
            time.sleep(3600); continue
        if s["pending_remaining"] == 0:
            time.sleep(idle_sleep)


def main():
    ap = argparse.ArgumentParser(prog="brain.runner")
    ap.add_argument("--once", action="store_true", help="single drain pass then exit")
    ap.add_argument("--cap", type=int, default=config.SAFE_CONCURRENCY)
    ap.add_argument("--max-rows", type=int, default=None)
    args = ap.parse_args()
    if args.once:
        import json
        print(json.dumps(drain_once(args.cap, args.max_rows), indent=2))
    else:
        daemon(args.cap)


if __name__ == "__main__":
    main()
