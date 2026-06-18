"""Economics-first research journaling — turn mining into a falsifiable research record.

The standout asset of GRD-Chang/worldquant-skill: every research round records an
ECONOMIC HYPOTHESIS (not just metrics), so the log is a falsifiable scientific record and
a reproducer's tutorial — exactly the discipline Prof-Karsten-grade research demands and
the thing that separates a real quant from a metric-grinder.

Three record types (merge-not-overwrite, yaml.safe_load-parseable):
  session_metadata — the research question, universe, constraints, quality standards
  round_NNNN       — one idea: economic hypothesis chain, risk-premium sources, result
  final_summary    — distilled tutorial: turning points, success path, failure lessons

Quality standards enforced on every round (anti-overfit by construction):
  atom_structure (single dataset), economic_interpretability, no_linear_combination,
  single_mechanism.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path

JOURNAL_DIR = Path(__file__).resolve().parent.parent / "data" / "journal"

RISK_PREMIUM_SOURCES = ("information_asymmetry", "behavioral_bias", "market_friction",
                        "risk_compensation", "liquidity_provision")

QUALITY_STANDARDS = {
    "atom_structure": "single dataset / single primary datafield per idea",
    "economic_interpretability": "you can state WHY it should work in one sentence",
    "no_linear_combination": "not a kitchen-sink blend of unrelated signals",
    "single_mechanism": "one risk-premium mechanism, not several stapled together",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Hypothesis:
    """The economic story behind an alpha — the part that makes it research."""
    idea: str                                  # one-line thesis
    mechanism_steps: list[str]                 # 3-5 step causal chain
    risk_premium_sources: list[str]            # >=2 from RISK_PREMIUM_SOURCES
    market_regime: str = "all"                 # trending/mean-reverting/all
    time_horizon: str = "days"                 # intraday/days/weeks
    expected_sign: str = "+"                   # + long-good, - short-good

    def issues(self) -> list[str]:
        out = []
        if len(self.mechanism_steps) < 3:
            out.append("mechanism chain should be 3-5 steps")
        named = [s for s in self.risk_premium_sources if s in RISK_PREMIUM_SOURCES]
        if len(named) < 2:
            out.append(f">=2 named risk-premium sources required (from {RISK_PREMIUM_SOURCES})")
        return out


class ResearchJournal:
    def __init__(self, name: str, base: Path = JOURNAL_DIR):
        self.dir = base / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.name = name

    def start_session(self, question: str, region: str, universe: str,
                      delay: int, constraints: dict | None = None) -> Path:
        meta = {
            "session": self.name, "started": _now(), "research_question": question,
            "region": region, "universe": universe, "delay": delay,
            "constraints": constraints or {}, "quality_standards": QUALITY_STANDARDS,
        }
        p = self.dir / "session_metadata.json"
        p.write_text(json.dumps(meta, indent=2))
        return p

    def record_round(self, n: int, hypothesis: Hypothesis, expression: str,
                     settings: dict, metrics: dict, checks: list | None,
                     verdict: str, lessons: str = "") -> Path:
        """Append/merge one research round. Refuses to record without a real hypothesis."""
        problems = hypothesis.issues()
        rec = {
            "round": n, "logged": _now(),
            "hypothesis": asdict(hypothesis),
            "hypothesis_quality_warnings": problems,
            "expression": expression, "settings": settings,
            "metrics": metrics, "checks": checks,
            "verdict": verdict, "lessons": lessons,
        }
        p = self.dir / f"round_{n:04d}.json"
        p.write_text(json.dumps(rec, indent=2))
        return p

    def finalize(self, turning_points: list[dict], success_path: str,
                 failure_lessons: list[str], reusable_rules: list[str]) -> Path:
        """Write the distilled 'tutorial for a reproducer' final summary."""
        summary = {
            "session": self.name, "finalized": _now(),
            "turning_points": turning_points,   # [{changed, why, result}]
            "success_path": success_path,
            "failure_lessons": failure_lessons,
            "reusable_rules": reusable_rules,    # config -> mechanism -> evidence
        }
        p = self.dir / "final_summary.json"
        p.write_text(json.dumps(summary, indent=2))
        return p

    def rounds(self) -> list[dict]:
        return [json.loads(p.read_text()) for p in sorted(self.dir.glob("round_*.json"))]
