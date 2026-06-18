"""The PLAN — a living strategy backlog that feeds the agent fleet.

Two-level orchestration:
  - PLAN items are STRATEGY DIRECTIONS (a dataset + operator family + economic hypothesis),
    e.g. "mine analyst estimate-revision momentum on analyst4, neutralize INDUSTRY".
  - Each loop cycle, the fleet turns the top PLAN items into concrete Fast Expressions and
    pushes them onto the backlog_submitter; the runner simulates them; results come back.
  - I (Orin/Claude) review what finished, mark items done/promising, and — crucially — when
    the PLAN runs low I ADD new directions so the fleet never starves.

This module is the machine-readable source of truth (data/plan.json) and renders PLAN.md for
humans. It is deliberately small: the *intelligence* lives in the loop (me); this just keeps
the strategy queue durable, ordered, and auditable across cycles.

Seeded from the SC-saturation insight: the account's 3 ACTIVE alphas are all reversion×volume,
so the opening PLAN deliberately pushes into UNSATURATED families/datasets.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from pathlib import Path

PLAN_JSON = Path(__file__).resolve().parent.parent / "data" / "plan.json"
PLAN_MD = Path(__file__).resolve().parent.parent / "PLAN.md"

STATUSES = ("todo", "active", "promising", "done", "dead")


@dataclass
class Strategy:
    id: str
    title: str
    dataset: str               # e.g. analyst4
    family: str                # operator/idea family for diversification
    hypothesis: str            # the economic why (>=1 sentence)
    neutralization: str = "SUBINDUSTRY"
    region: str = "USA"
    status: str = "todo"
    priority: float = 1.0
    cycles_run: int = 0
    best_sharpe: float | None = None
    notes: str = ""
    created: str = ""
    updated: str = ""


# Opening strategy set — deliberately spans NEW families (you're saturated on reversion×volume).
SEED_STRATEGIES = [
    Strategy("anl-rev", "Analyst estimate-revision momentum", "analyst4", "analyst",
             "Sell-side EPS/target revisions underreact (info diffusion); rising revisions predict drift.",
             neutralization="INDUSTRY"),
    Strategy("anl-disp", "Analyst forecast dispersion / disagreement", "model17", "analyst",
             "High disagreement → overpricing (behavioral); short high-dispersion names.",
             neutralization="INDUSTRY"),
    Strategy("news-sent", "News-sentiment decay", "news12", "news",
             "News sentiment is impounded with lag; decayed sentiment predicts short-horizon drift.",
             neutralization="SUBINDUSTRY"),
    Strategy("soc-buzz", "Social-media attention/buzz", "socialmedia12", "sentiment",
             "Retail attention spikes precede short-term reversal (liquidity provision premium).",
             neutralization="SUBINDUSTRY"),
    Strategy("opt-skew", "Options-implied skew / vol", "option8", "options",
             "Implied skew encodes crash fear / informed positioning ahead of spot moves.",
             neutralization="MARKET"),
    Strategy("val-yield", "Fundamental yield (EV/earnings/cashflow)", "fundamental6", "value",
             "Cheapness vs peers earns a value risk premium; rank within sector.",
             neutralization="INDUSTRY"),
    Strategy("risk-resid", "Systematic-risk residual reversal", "model51", "risk",
             "Idiosyncratic returns (beta-neutralised) mean-revert faster than total returns.",
             neutralization="MARKET"),
    Strategy("earn-drift", "Post-earnings-announcement drift", "earnings4", "earnings",
             "Prices underreact to earnings surprises → drift in the surprise direction.",
             neutralization="SUBINDUSTRY"),
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Plan:
    def __init__(self, path: Path = PLAN_JSON):
        self.path = path
        self.items: list[Strategy] = self._load()

    def _load(self) -> list[Strategy]:
        if self.path.exists():
            return [Strategy(**d) for d in json.loads(self.path.read_text())]
        return []

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps([asdict(s) for s in self.items], indent=2))
        self.render_md()

    def seed_if_empty(self) -> bool:
        if self.items:
            return False
        now = _now()
        for s in SEED_STRATEGIES:
            s.created = s.updated = now
        self.items = list(SEED_STRATEGIES)
        self.save()
        return True

    def add(self, s: Strategy) -> None:
        s.created = s.updated = _now()
        self.items.append(s)
        self.save()

    def get(self, sid: str) -> Strategy | None:
        return next((s for s in self.items if s.id == sid), None)

    def update(self, sid: str, **kw) -> None:
        s = self.get(sid)
        if not s:
            return
        for k, v in kw.items():
            if hasattr(s, k):
                setattr(s, k, v)
        s.updated = _now()
        self.save()

    def next_todo(self, n: int = 3) -> list[Strategy]:
        todo = [s for s in self.items if s.status in ("todo", "active")]
        return sorted(todo, key=lambda s: -s.priority)[:n]

    def open_count(self) -> int:
        return sum(1 for s in self.items if s.status in ("todo", "active"))

    def needs_refill(self, low_water: int = 2) -> bool:
        """True when the fleet is about to run out of fresh directions."""
        return self.open_count() <= low_water

    def summary(self) -> dict:
        from collections import Counter
        return dict(Counter(s.status for s in self.items))

    def render_md(self) -> None:
        lines = ["# PLAN — strategy backlog (auto-rendered from data/plan.json)\n",
                 f"_Updated {_now()}_  ·  open: {self.open_count()}  ·  {self.summary()}\n",
                 "| pri | status | id | dataset | family | best Sharpe | title |",
                 "|----:|--------|----|---------|--------|------------:|-------|"]
        for s in sorted(self.items, key=lambda s: (-s.priority, s.status)):
            bs = f"{s.best_sharpe:.2f}" if s.best_sharpe is not None else "—"
            lines.append(f"| {s.priority:.1f} | {s.status} | {s.id} | {s.dataset} | "
                         f"{s.family} | {bs} | {s.title} |")
        lines.append("\n## Hypotheses\n")
        for s in self.items:
            lines.append(f"- **{s.id}** ({s.dataset}, neut={s.neutralization}): {s.hypothesis}")
        PLAN_MD.write_text("\n".join(lines))
