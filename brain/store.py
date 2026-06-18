"""Local persistence — a private alpha library.

Every expression we ever simulate is recorded here with its settings hash and IS
metrics. This does two jobs:

  1. **Dedup** — never burn a simulation slot re-running an expression+settings combo
     we've already tested.
  2. **Memory** — accumulate a searchable history of what works, so mining gets
     smarter over time and survivors can be reviewed/queued for submission.

Pure stdlib sqlite3, no ORM. The DB file lives next to the toolkit.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Iterable

DB_PATH = Path(__file__).resolve().parent.parent / "alphas.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS alphas (
    sig            TEXT PRIMARY KEY,     -- hash(expression + settings)
    expression     TEXT NOT NULL,
    settings_json  TEXT NOT NULL,
    alpha_id       TEXT,                 -- BRAIN alpha id once simulated
    sim_id         TEXT,
    sharpe         REAL,
    fitness        REAL,
    turnover       REAL,
    returns        REAL,
    drawdown       REAL,
    margin         REAL,
    long_count     INTEGER,
    short_count    INTEGER,
    checks_json    TEXT,                 -- raw is.checks array
    grade          TEXT,
    passed_gates   INTEGER DEFAULT 0,    -- 1 if it cleared our MetricGates
    self_corr      REAL,                 -- max self-correlation if computed
    status         TEXT,                 -- queued|submitted|rejected|UNSUBMITTED...
    note           TEXT,
    created_at     REAL,
    updated_at     REAL
);
CREATE INDEX IF NOT EXISTS idx_alphas_passed ON alphas(passed_gates);
CREATE INDEX IF NOT EXISTS idx_alphas_status ON alphas(status);
CREATE INDEX IF NOT EXISTS idx_alphas_sharpe ON alphas(sharpe);
"""


def signature(expression: str, settings: dict[str, Any]) -> str:
    blob = expression.strip() + "|" + json.dumps(settings, sort_keys=True)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


class AlphaStore:
    def __init__(self, path: str | Path = DB_PATH):
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    # -- dedup ---------------------------------------------------------------
    def already_tested(self, expression: str, settings: dict[str, Any]) -> bool:
        sig = signature(expression, settings)
        cur = self.conn.execute(
            "SELECT 1 FROM alphas WHERE sig=? AND alpha_id IS NOT NULL", (sig,))
        return cur.fetchone() is not None

    # -- writes --------------------------------------------------------------
    def record_result(self, expression: str, settings: dict[str, Any],
                       alpha_id: str | None, sim_id: str | None,
                       metrics: dict[str, Any], checks: list | None,
                       grade: str | None, passed: bool, status: str) -> None:
        sig = signature(expression, settings)
        now = time.time()
        self.conn.execute(
            """INSERT INTO alphas
               (sig, expression, settings_json, alpha_id, sim_id, sharpe, fitness,
                turnover, returns, drawdown, margin, long_count, short_count,
                checks_json, grade, passed_gates, status, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(sig) DO UPDATE SET
                 alpha_id=excluded.alpha_id, sim_id=excluded.sim_id,
                 sharpe=excluded.sharpe, fitness=excluded.fitness,
                 turnover=excluded.turnover, returns=excluded.returns,
                 drawdown=excluded.drawdown, margin=excluded.margin,
                 long_count=excluded.long_count, short_count=excluded.short_count,
                 checks_json=excluded.checks_json, grade=excluded.grade,
                 passed_gates=excluded.passed_gates, status=excluded.status,
                 updated_at=excluded.updated_at""",
            (sig, expression, json.dumps(settings, sort_keys=True), alpha_id, sim_id,
             metrics.get("sharpe"), metrics.get("fitness"), metrics.get("turnover"),
             metrics.get("returns"), metrics.get("drawdown"), metrics.get("margin"),
             metrics.get("longCount"), metrics.get("shortCount"),
             json.dumps(checks) if checks is not None else None,
             grade, 1 if passed else 0, status, now, now),
        )
        self.conn.commit()

    def set_status(self, sig: str, status: str, note: str | None = None,
                   self_corr: float | None = None) -> None:
        self.conn.execute(
            "UPDATE alphas SET status=?, note=COALESCE(?,note), self_corr=COALESCE(?,self_corr), updated_at=? WHERE sig=?",
            (status, note, self_corr, time.time(), sig))
        self.conn.commit()

    # -- reads ---------------------------------------------------------------
    def survivors(self, limit: int = 50) -> list[sqlite3.Row]:
        """Gate-passing alphas not yet submitted, best Sharpe first."""
        return list(self.conn.execute(
            "SELECT * FROM alphas WHERE passed_gates=1 AND status NOT IN "
            "('submitted','rejected') ORDER BY ABS(sharpe) DESC LIMIT ?", (limit,)))

    def all_expressions(self) -> set[str]:
        return {r[0] for r in self.conn.execute("SELECT expression FROM alphas")}

    def summary(self) -> dict[str, int]:
        q = lambda sql: self.conn.execute(sql).fetchone()[0]
        return {
            "total": q("SELECT COUNT(*) FROM alphas"),
            "passed": q("SELECT COUNT(*) FROM alphas WHERE passed_gates=1"),
            "submitted": q("SELECT COUNT(*) FROM alphas WHERE status='submitted'"),
        }

    def close(self):
        self.conn.close()
