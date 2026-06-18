"""Quota & concurrency economics — model BRAIN's operational limits so loops stay legal.

The platform throttles hard, and hitting limits gets your account penalty-boxed. This
module encodes the limits exactly so the miner self-governs instead of getting 429'd.

Synthesised from: worldquant-miner (`simulation_counter.py` ~5000 sims/day counted in
EST/UTC-5 with a warning at 4000; `slot_manager.py` 8 concurrent slots where a GLB-region
sim consumes 2; 0.5s spacing between submits; re-auth every ~200 calls) and WQ-Brain /
Miasyster (3-concurrent-sim practical cap per account; 429 + Retry-After backoff;
CONCURRENT_SIMULATION_LIMIT detail string).

Daily count persists to data/quota.json keyed by the EST date so it survives restarts.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

_QUOTA_FILE = Path(__file__).resolve().parent.parent / "data" / "quota.json"

# Platform economics (community-verified; conservative).
DAILY_SIM_LIMIT = 5000
DAILY_WARN_AT = 4000
SUBMIT_DAILY_LIMIT = 1          # practical: submit ~1 high-quality alpha/day
TOTAL_SLOTS = 8                 # concurrent simulation slots
GLB_SLOT_COST = 2              # a GLB-region sim eats two slots
SAFE_CONCURRENCY = 3           # polite real-world cap per account
SUBMIT_SPACING_S = 0.5         # min seconds between submit calls
REAUTH_EVERY_CALLS = 200       # refresh session inside long check loops

_EST = timezone(timedelta(hours=-5))


def est_date() -> str:
    return datetime.now(_EST).strftime("%Y-%m-%d")


class QuotaManager:
    """Tracks the daily simulation budget in EST, persisted across runs."""

    def __init__(self, path: Path = _QUOTA_FILE):
        self.path = path
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text())
        except Exception:
            return {}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._data, indent=2))

    def used_today(self) -> int:
        return int(self._data.get(est_date(), {}).get("sims", 0))

    def submits_today(self) -> int:
        return int(self._data.get(est_date(), {}).get("submits", 0))

    def remaining(self) -> int:
        return max(0, DAILY_SIM_LIMIT - self.used_today())

    def can_simulate(self, n: int = 1) -> bool:
        return self.used_today() + n <= DAILY_SIM_LIMIT

    def can_submit(self) -> bool:
        return self.submits_today() < SUBMIT_DAILY_LIMIT

    def record_sim(self, n: int = 1) -> None:
        with self._lock:
            d = self._data.setdefault(est_date(), {"sims": 0, "submits": 0})
            d["sims"] = d.get("sims", 0) + n
            self._save()
            if d["sims"] == DAILY_WARN_AT or (d["sims"] > DAILY_WARN_AT and d["sims"] % 100 == 0):
                print(f"[quota] WARNING: {d['sims']}/{DAILY_SIM_LIMIT} sims used today (EST)")

    def record_submit(self, n: int = 1) -> None:
        with self._lock:
            d = self._data.setdefault(est_date(), {"sims": 0, "submits": 0})
            d["submits"] = d.get("submits", 0) + n
            self._save()


class SlotManager:
    """A semaphore that models BRAIN's concurrent-slot accounting (GLB costs 2)."""

    def __init__(self, slots: int = SAFE_CONCURRENCY):
        self._sem = threading.Semaphore(slots)
        self._last_submit = 0.0
        self._submit_lock = threading.Lock()

    def acquire(self, region: str = "USA") -> int:
        cost = GLB_SLOT_COST if region.upper() == "GLB" else 1
        for _ in range(cost):
            self._sem.acquire()
        return cost

    def release(self, cost: int = 1) -> None:
        for _ in range(cost):
            self._sem.release()

    def submit_gate(self) -> None:
        """Enforce minimum spacing between submit calls."""
        with self._submit_lock:
            dt = time.time() - self._last_submit
            if dt < SUBMIT_SPACING_S:
                time.sleep(SUBMIT_SPACING_S - dt)
            self._last_submit = time.time()
