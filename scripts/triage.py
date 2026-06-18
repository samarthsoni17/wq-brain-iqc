#!/usr/bin/env python3
"""Triage drained candidates → gate → before/after Δ + self-corr → ranked submit shortlist.

Applies the team-lead discipline: an alpha is only worth submitting if it passes all IS
checks AND raises the merged-pool score (before/after Δ). Never submits — prints a shortlist
for human decision (`python -m brain.cli submit <id> --confirm`).
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brain.client import BrainClient

# Gate thresholds (team-lead aligned: fitness>1, turnover 15-35% preferred, sharpe>1.25)
MIN_SHARPE, MIN_FIT = 1.25, 1.0
TURN_LO, TURN_HI = 0.15, 0.50          # 15-35% ideal; allow ≤50% but flag
CHECKS_IGNORE = {"SELF_CORRELATION", "MATCHES_COMPETITION"}  # SC computed at submit


def gate(metrics, checks):
    fails = [c["name"] for c in (checks or [])
             if c.get("result") == "FAIL" and c.get("name") not in CHECKS_IGNORE]
    sh = abs(metrics.get("sharpe") or 0); fit = abs(metrics.get("fitness") or 0)
    to = metrics.get("turnover") or 0
    ok = (not fails) and sh >= MIN_SHARPE and fit >= MIN_FIT and TURN_LO <= to <= TURN_HI
    return ok, fails


def main():
    con = sqlite3.connect("alphas.db"); con.row_factory = sqlite3.Row
    rows = con.execute("SELECT family,expression,alpha_id,result_json FROM backlog "
                       "WHERE status='done'").fetchall()
    survivors = []
    for r in rows:
        res = json.loads(r["result_json"]); m = res.get("metrics") or {}
        ok, fails = gate(m, res.get("checks"))
        if ok:
            survivors.append({"family": r["family"], "expr": r["expression"],
                              "alpha": r["alpha_id"], **m})
    survivors.sort(key=lambda x: -abs(x.get("fitness") or 0))
    print(f"{len(survivors)} candidates passed the IS gate. Computing before/after Δ + self-corr...\n")

    c = BrainClient()
    shortlist = []
    for s in survivors[:12]:
        ba = c.before_after_performance(s["alpha"]) or {}
        sc = c.self_correlation(s["alpha"])
        s["delta"] = ba.get("change"); s["sc"] = sc
        shortlist.append(s)
        print(f"[{s['family'][:14]}] sh={s['sharpe']:.2f} fit={s['fitness']:.2f} "
              f"to={s['turnover']:.1%} Δscore={s['delta']} selfcorr={sc} alpha={s['alpha']}")
        print(f"     {s['expr']}")
    # submit-worthy = positive Δ and self-corr < 0.7
    print("\n=== SUBMIT-WORTHY (Δ>=50, self-corr<0.7) ===")
    for s in sorted(shortlist, key=lambda x: -(x.get("delta") or -9e9)):
        if (s.get("delta") or 0) >= 50 and (s.get("sc") is None or s["sc"] < 0.7):
            print(f"  Δ+{s['delta']} sc={s['sc']} {s['alpha']}  {s['expr'][:60]}")
    con.close()


if __name__ == "__main__":
    main()
