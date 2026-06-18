"""Backlog scheduler — the central bottleneck queue that serialises BRAIN's 3-wide limit.

THE DESIGN (token-efficient agentic mining):
  - Many LLM agents (ephemeral) each GENERATE candidate alphas and `enqueue()` them as
    structured rows. Agents never poll BRAIN, never wait in natural language, never run a
    simulation themselves — they write rows and exit. That keeps expensive LLM tokens on
    GENERATION + DECISION only.
  - A single deterministic RUNNER (brain.runner, pure Python, NO LLM) drains this queue at
    exactly the platform's concurrent-sim cap (3), validates+dedups locally first, simulates,
    and writes IS metrics + checks back onto the row.
  - Agents later read their results with `results_for(agent_id)` — structured, not prose.

This table is the single source of truth and the single bottleneck. It lives in the same
SQLite file as the alpha library (alphas.db), so the backlog, the proven-alpha store, and OS
tracking are one coherent database.

Status lifecycle:  pending -> claimed -> {done | failed | skipped(dedup/invalid)}
Priority: higher runs sooner. Set it from expected orthogonality (low local-similarity = high).
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from .store import DB_PATH, signature

_SCHEMA = """
CREATE TABLE IF NOT EXISTS backlog (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    sig           TEXT,                 -- hash(expr+settings) for cross-table dedup
    agent_id      TEXT,                 -- which researcher enqueued it
    expression    TEXT NOT NULL,
    settings_json TEXT NOT NULL,
    hypothesis    TEXT,                 -- one-line economic rationale
    family        TEXT,                 -- operator family (for diversification)
    priority      REAL DEFAULT 0,       -- higher = drained sooner
    status        TEXT DEFAULT 'pending',
    alpha_id      TEXT,
    sim_id        TEXT,
    result_json   TEXT,                 -- {metrics, checks, passed, reasons}
    error         TEXT,
    created_at    REAL,
    claimed_at    REAL,
    done_at       REAL
);
CREATE INDEX IF NOT EXISTS idx_backlog_status ON backlog(status, priority DESC, id);
CREATE INDEX IF NOT EXISTS idx_backlog_agent  ON backlog(agent_id);
"""


class BacklogSubmitter:
    def __init__(self, path: str | Path = DB_PATH):
        self.conn = sqlite3.connect(str(path), timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")  # concurrent reader/writer safety
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    # -- producers (agents) --------------------------------------------------
    def enqueue(self, expression: str, settings: dict[str, Any], agent_id: str = "manual",
                hypothesis: str = "", family: str = "", priority: float = 0.0) -> int | None:
        """Add one candidate. Returns row id, or None if it's an exact dup already queued."""
        sig = signature(expression, settings)
        # skip if an identical expr+settings is already pending/claimed/done in the backlog
        dup = self.conn.execute(
            "SELECT 1 FROM backlog WHERE sig=? AND status IN ('pending','claimed','done')",
            (sig,)).fetchone()
        if dup:
            return None
        cur = self.conn.execute(
            """INSERT INTO backlog (sig, agent_id, expression, settings_json, hypothesis,
                                    family, priority, status, created_at)
               VALUES (?,?,?,?,?,?,?, 'pending', ?)""",
            (sig, agent_id, expression, json.dumps(settings, sort_keys=True),
             hypothesis, family, priority, time.time()))
        self.conn.commit()
        return cur.lastrowid

    def enqueue_many(self, items: list[dict], agent_id: str = "manual") -> dict:
        """Bulk enqueue. Each item: {expression, settings, hypothesis?, family?, priority?}."""
        added, skipped = 0, 0
        for it in items:
            rid = self.enqueue(it["expression"], it["settings"], agent_id,
                               it.get("hypothesis", ""), it.get("family", ""),
                               it.get("priority", 0.0))
            added += rid is not None
            skipped += rid is None
        return {"added": added, "skipped_dups": skipped}

    # -- consumer (runner) — atomic claim ------------------------------------
    def claim(self, n: int) -> list[sqlite3.Row]:
        """Atomically claim up to n highest-priority pending rows (multi-process safe)."""
        if n <= 0:
            return []
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            ids = [r[0] for r in self.conn.execute(
                "SELECT id FROM backlog WHERE status='pending' "
                "ORDER BY priority DESC, id ASC LIMIT ?", (n,)).fetchall()]
            now = time.time()
            for i in ids:
                self.conn.execute(
                    "UPDATE backlog SET status='claimed', claimed_at=? WHERE id=?", (now, i))
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        if not ids:
            return []
        q = ",".join("?" * len(ids))
        return list(self.conn.execute(f"SELECT * FROM backlog WHERE id IN ({q})", ids))

    def complete(self, row_id: int, alpha_id: str | None, sim_id: str | None,
                 result: dict) -> None:
        self.conn.execute(
            "UPDATE backlog SET status='done', alpha_id=?, sim_id=?, result_json=?, done_at=? "
            "WHERE id=?", (alpha_id, sim_id, json.dumps(result), time.time(), row_id))
        self.conn.commit()

    def fail(self, row_id: int, error: str, status: str = "failed") -> None:
        self.conn.execute(
            "UPDATE backlog SET status=?, error=?, done_at=? WHERE id=?",
            (status, error[:300], time.time(), row_id))
        self.conn.commit()

    def requeue_stale_claims(self, older_than_s: float = 1800) -> int:
        """Return claims that never finished (runner crashed) back to pending."""
        cutoff = time.time() - older_than_s
        cur = self.conn.execute(
            "UPDATE backlog SET status='pending' WHERE status='claimed' AND claimed_at < ?",
            (cutoff,))
        self.conn.commit()
        return cur.rowcount

    # -- readers (agents / dashboards) --------------------------------------
    def results_for(self, agent_id: str, only_done: bool = True) -> list[dict]:
        sql = "SELECT * FROM backlog WHERE agent_id=?"
        if only_done:
            sql += " AND status='done'"
        rows = self.conn.execute(sql + " ORDER BY done_at DESC", (agent_id,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["result"] = json.loads(d["result_json"]) if d["result_json"] else None
            out.append(d)
        return out

    def pending_count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM backlog WHERE status='pending'").fetchone()[0]

    def stats(self) -> dict:
        rows = self.conn.execute("SELECT status, COUNT(*) FROM backlog GROUP BY status").fetchall()
        return {r[0]: r[1] for r in rows}

    def close(self):
        self.conn.close()
