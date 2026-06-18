"""Deterministic self-improvement — breed better alphas from our PROVEN best.

This is the exploitation half of the system (the launchd/python half). It scrapes the best
alphas we already have — from the local store, from BRAIN-side good-but-unsubmitted alphas,
and from our ACTIVE submissions — ranks them by IS (and OS when available), generates genetic
variants of the top seeds, validates them locally, and enqueues them onto the backlog_submitter
for the runner to drain. No LLM, no tokens; it just keeps compounding what works.

The /loop half (me) handles exploration — NEW families from the PLAN. Together: exploit + explore.
"""
from __future__ import annotations

from .backlog_submitter import BacklogSubmitter
from .client import BrainClient
from .config import SimSettings
from .store import AlphaStore
from .similarity import max_similarity, family_saturated
from .validator import validate_expression
from . import genetic


def _rank_key(a: dict) -> float:
    """Score a candidate seed: realized OS Sharpe if present, else IS Sharpe (abs)."""
    os_s = a.get("realized_os_sharpe")
    if os_s is not None:
        return abs(os_s) + 0.5  # prefer anything with real OS signal
    return abs(a.get("sharpe") or a.get("is_sharpe") or 0)


def gather_best(client: BrainClient, store: AlphaStore, top: int = 6) -> list[dict]:
    """Union of best seeds from local store survivors + BRAIN harvest, dedup by expression."""
    seeds: dict[str, dict] = {}
    for r in store.survivors(limit=100):
        seeds.setdefault(r["expression"], {"expression": r["expression"], "sharpe": r["sharpe"]})
    try:
        for a in client.harvest_alphas(sharpe_min=1.0, fitness_min=0.8):
            reg = a.get("regular")
            code = reg.get("code") if isinstance(reg, dict) else reg
            if code:
                seeds.setdefault(code, {"expression": code,
                                        "sharpe": (a.get("is") or {}).get("sharpe")})
    except Exception:
        pass
    ranked = sorted(seeds.values(), key=_rank_key, reverse=True)
    return ranked[:top]


def improve(client: BrainClient | None = None, top_seeds: int = 6,
            settings: SimSettings | None = None, accepted_exprs: list[str] | None = None) -> dict:
    """One self-improvement pass: best seeds -> genetic variants -> validate -> enqueue."""
    client = client or BrainClient()
    store = AlphaStore()
    bl = BacklogSubmitter()
    settings = settings or SimSettings()
    st = settings.to_payload()
    accepted = accepted_exprs or [r["expression"] for r in store.survivors(limit=200)]

    best = gather_best(client, store, top_seeds)
    enqueued, skipped_sat = 0, 0
    for seed in best:
        # SC-saturation guard: if this family is already tapped out, don't breed more of it
        if family_saturated(seed["expression"], accepted, cap=4):
            skipped_sat += 1
            continue
        for variant in genetic.evolve([seed], pop_cap=12):
            if not validate_expression(variant).ok:
                continue
            sim, _ = max_similarity(variant, accepted) if accepted else (0.0, None)
            rid = bl.enqueue(variant, st, agent_id="auto_improve",
                             hypothesis=f"genetic variant of best seed (sharpe={seed.get('sharpe')})",
                             priority=round(1.0 - sim, 3))
            enqueued += rid is not None
    out = {"seeds_considered": len(best), "skipped_saturated_families": skipped_sat,
           "variants_enqueued": enqueued, "backlog_pending": bl.pending_count()}
    bl.close(); store.close()
    return out
