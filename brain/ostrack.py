"""Out-of-sample (OS) performance tracking — the thing every community repo skipped.

IS metrics are what you see at simulation time; OS is how the alpha behaves on data it never
saw — the only number that matters for a live book. Verified live (2026-06-17): the platform's
`os` block exposes `osISSharpeRatio` / `preCloseSharpeRatio` / an `os.checks` array, but those
stay PENDING until the OS window matures. The reliable signal is the **PnL recordset**
(`GET /alphas/{id}/recordsets/pnl`), from which we compute REALIZED OS Sharpe ourselves by
splitting the daily-PnL series at the alpha's submission date. We also capture
`is.selfCorrelation` / `is.prodCorrelation` (carried directly in the `is` block).

Snapshots accumulate (one row per refresh) → a longitudinal decay record.
"""
from __future__ import annotations

import math
import sqlite3
import time
from datetime import datetime
from pathlib import Path

from .client import BrainClient
from .store import DB_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS os_snapshots (
    alpha_id          TEXT NOT NULL,
    ts                REAL NOT NULL,
    stage             TEXT,
    status            TEXT,
    grade             TEXT,
    date_submitted    TEXT,
    is_sharpe         REAL,
    os_is_sharpe_ratio REAL,   -- platform's osISSharpeRatio (often PENDING/null early)
    realized_os_sharpe REAL,   -- computed by us from post-submission daily PnL
    os_pnl_days       INTEGER, -- # of OS trading days used
    self_corr         REAL,
    prod_corr         REAL,
    expression        TEXT,
    PRIMARY KEY (alpha_id, ts)
);
CREATE INDEX IF NOT EXISTS idx_os_alpha ON os_snapshots(alpha_id, ts);
"""


def _realized_sharpe_from_pnl(records: list, since_date: str | None) -> tuple[float | None, int]:
    """Daily PnL records are cumulative [date, pnl]. Diff to daily, filter to OS window,
    annualised Sharpe = mean/std*sqrt(252)."""
    series = [(r[0], r[1]) for r in records if isinstance(r, list) and len(r) >= 2 and r[1] is not None]
    if len(series) < 30:
        return None, 0
    # daily increments
    daily = []
    for i in range(1, len(series)):
        d, cum = series[i]
        daily.append((d, cum - series[i - 1][1]))
    if since_date:
        cut = since_date[:10]
        daily = [(d, v) for d, v in daily if str(d)[:10] >= cut]
    vals = [v for _, v in daily]
    if len(vals) < 20:
        return None, len(vals)
    mean = sum(vals) / len(vals)
    var = sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)
    std = math.sqrt(var)
    if std == 0:
        return None, len(vals)
    return round(mean / std * math.sqrt(252), 3), len(vals)


class OSTracker:
    def __init__(self, path: str | Path = DB_PATH):
        self.conn = sqlite3.connect(str(path), timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    def _pnl(self, client: BrainClient, alpha_id: str) -> list:
        r = client.s.get(f"/alphas/{alpha_id}/recordsets/pnl")
        if r.status_code != 200 or not r.text.strip():
            return []
        try:
            return r.json().get("records", [])
        except Exception:
            return []

    def snapshot(self, client: BrainClient, alpha_ids: list[str] | None = None) -> dict:
        """Pull OS stats for the given alphas (default: all your ACTIVE/submitted ones)."""
        if alpha_ids is None:
            rows = client.harvest_alphas(sharpe_min=-99, fitness_min=-99, turnover_min=-99,
                                         status="ACTIVE")
            alpha_ids = [a.get("id") for a in rows if a.get("id")]
        now = time.time()
        recorded = 0
        for aid in alpha_ids:
            a = client.s.get(f"/alphas/{aid}").json()
            os_block = a.get("os") or {}
            is_block = a.get("is") or {}
            reg = a.get("regular")
            code = reg.get("code") if isinstance(reg, dict) else reg
            # split the PnL series at the platform's OS holdout boundary (os.startDate),
            # falling back to the submission date if absent.
            os_start = os_block.get("startDate") or a.get("dateSubmitted")
            realized, ndays = _realized_sharpe_from_pnl(self._pnl(client, aid), os_start)
            self.conn.execute(
                """INSERT OR REPLACE INTO os_snapshots
                   (alpha_id, ts, stage, status, grade, date_submitted, is_sharpe,
                    os_is_sharpe_ratio, realized_os_sharpe, os_pnl_days, self_corr, prod_corr, expression)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (aid, now, a.get("stage"), a.get("status"), a.get("grade"),
                 a.get("dateSubmitted"), is_block.get("sharpe"),
                 os_block.get("osISSharpeRatio"), realized, ndays,
                 is_block.get("selfCorrelation"), is_block.get("prodCorrelation"), code))
            recorded += 1
        self.conn.commit()
        return {"snapshotted": recorded, "alphas": alpha_ids}

    def history(self, alpha_id: str) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM os_snapshots WHERE alpha_id=? ORDER BY ts", (alpha_id,))]

    def latest(self) -> list[dict]:
        """Most-recent snapshot per alpha, with IS→OS realized Sharpe haircut."""
        rows = self.conn.execute(
            "SELECT * FROM os_snapshots s WHERE ts = "
            "(SELECT MAX(ts) FROM os_snapshots WHERE alpha_id=s.alpha_id) "
            "ORDER BY realized_os_sharpe DESC NULLS LAST").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            if d.get("is_sharpe") and d.get("realized_os_sharpe") is not None:
                d["is_os_haircut"] = round(d["realized_os_sharpe"] - d["is_sharpe"], 3)
            out.append(d)
        return out

    def close(self):
        self.conn.close()
