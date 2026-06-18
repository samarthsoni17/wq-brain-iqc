"""Alpha mining — generate candidate Fast Expressions, simulate, filter, persist.

The generator is template-driven, not random: it composes verified operators over
real datafields using idioms that tend to produce well-behaved, low-turnover signals
(ranks of time-series changes, z-scores of ratios, decayed reversions, group-neutral
factors). Every idiom is parameterised so one dataset yields many testable variants.

Pipeline per run:
    generate -> dedup vs store -> batch_simulate -> evaluate gates -> persist -> queue survivors

Nothing is ever auto-submitted. Survivors land in the store with status='queued'
for a human to review and submit.
"""
from __future__ import annotations

import itertools
from typing import Iterable

from .client import BrainClient, SimResult
from .config import SimSettings, LOCAL_SIM_TEXT_LIMIT
from .store import AlphaStore, signature
from .validator import validate_expression
from .similarity import is_too_similar
from .quota import QuotaManager
from . import genetic

# ---------------------------------------------------------------------------
# Expression templates. {f} = a datafield, {g} = a group field, {d} = a window.
# These encode common, robust alpha idioms — each is a *family*, expanded below.
# ---------------------------------------------------------------------------
TS_WINDOWS = [5, 10, 22, 66]
GROUP_FIELDS = ["subindustry", "industry", "sector"]

TEMPLATES = [
    # reversion: short recent winners (negative ts movement ranked)
    "-ts_rank(ts_delta({f}, {d}), {d})",
    # cross-sectional rank of a smoothed level
    "rank(ts_mean({f}, {d}))",
    # z-score of a field normalised by its own history
    "ts_zscore({f}, {d})",
    # decayed momentum
    "ts_decay_linear(ts_delta({f}, {d}), {d})",
    # group-neutral rank — removes sector beta
    "group_rank({f}, {g})",
    # winsorised, scaled raw factor
    "scale(winsorize(rank({f}), std=4))",
    # correlation of field to returns (lead-lag)
    "-ts_corr(rank({f}), rank(returns), {d})",
    # conditional: only trade when liquidity present
    "trade_when(volume > ts_mean(volume, {d}), -ts_delta({f}, {d}), -1)",
]


def expand_templates(fields: Iterable[str],
                     templates: list[str] | None = None,
                     windows: list[int] | None = None,
                     groups: list[str] | None = None) -> list[str]:
    """Cross a set of datafields with the idiom templates into concrete expressions."""
    templates = templates or TEMPLATES
    windows = windows or TS_WINDOWS
    groups = groups or GROUP_FIELDS
    out: list[str] = []
    for f, tpl in itertools.product(fields, templates):
        needs_d = "{d}" in tpl
        needs_g = "{g}" in tpl
        d_opts = windows if needs_d else [None]
        g_opts = groups if needs_g else [None]
        for d, g in itertools.product(d_opts, g_opts):
            expr = tpl.format(f=f, d=d if d is not None else "", g=g if g is not None else "")
            out.append(expr)
    # de-dup identical strings
    return sorted(set(out))


def fields_from_dataset(client: BrainClient, dataset_id: str, region="USA",
                        delay=1, universe="TOP3000", max_fields=15,
                        types=("MATRIX",)) -> list[str]:
    """Pull real, simulatable field ids from a dataset (MATRIX type = per-name values)."""
    rows = client.all_datafields(dataset_id, region=region, delay=delay, universe=universe)
    picked = [r["id"] for r in rows if r.get("type") in types]
    return picked[:max_fields]


def _prefilter(candidates: list[str], store: AlphaStore, st_payload: dict,
               submitted_catalog: list[str]) -> tuple[list[str], dict]:
    """Apply the free local gates BEFORE spending sim slots:
       dedup vs store -> local FastExpr validation -> local SC text-similarity prune."""
    dropped = {"already_tested": 0, "invalid": 0, "too_similar": 0}
    fresh: list[str] = []
    seen_this_round: list[str] = []
    for e in candidates:
        if store.already_tested(e, st_payload):
            dropped["already_tested"] += 1
            continue
        if not validate_expression(e).ok:
            dropped["invalid"] += 1
            continue
        if submitted_catalog and is_too_similar(e, submitted_catalog, LOCAL_SIM_TEXT_LIMIT):
            dropped["too_similar"] += 1
            continue
        # also avoid near-duplicates within this very round
        if is_too_similar(e, seen_this_round, LOCAL_SIM_TEXT_LIMIT):
            dropped["too_similar"] += 1
            continue
        fresh.append(e)
        seen_this_round.append(e)
    return fresh, dropped


def mine(client: BrainClient, store: AlphaStore, fields: list[str],
         settings: SimSettings | None = None, max_candidates: int = 60,
         dry_run: bool = False, evolve_from_survivors: bool = True) -> dict:
    """One mining round with full local pre-flight gating.

    Pipeline: generate (+evolve proven seeds) -> dedup -> local validate -> local SC
    prune -> quota check -> batch simulate -> gate -> persist survivors as 'queued'.
    """
    settings = settings or SimSettings()
    st_payload = settings.to_payload()
    quota = QuotaManager()

    candidates = expand_templates(fields)
    # breed variants from already-queued survivors (genetic EXPLOIT/EXPLORE/RECOMBINE)
    if evolve_from_survivors:
        seeds = [{"expression": r["expression"], "sharpe": r["sharpe"]}
                 for r in store.survivors(limit=8)]
        if seeds:
            candidates += genetic.evolve(seeds)

    submitted_catalog = [r["expression"] for r in store.survivors(limit=200)]
    fresh, dropped = _prefilter(candidates, store, st_payload, submitted_catalog)
    fresh = fresh[:max_candidates]

    # never exceed the daily simulation budget
    if not quota.can_simulate(len(fresh)):
        fresh = fresh[:quota.remaining()]

    if dry_run:
        return {"generated": len(candidates), "dropped_locally": dropped,
                "fresh": len(fresh), "would_simulate": fresh[:10],
                "quota_remaining": quota.remaining(), "simulated": 0}

    results = client.batch_simulate(fresh, settings)
    quota.record_sim(len(fresh))

    queued, tested = 0, 0
    for res in results:
        if res.error and not res.ok:
            continue
        tested += 1
        passed, reasons = client.evaluate(res)
        status = "queued" if passed else "tested"
        store.record_result(res.expression, res.settings, res.alpha_id, res.sim_id,
                            res.metrics or {}, res.checks, res.grade, passed, status)
        if passed:
            queued += 1
    return {"generated": len(candidates), "dropped_locally": dropped,
            "fresh": len(fresh), "simulated": tested, "queued_survivors": queued,
            "quota_remaining": quota.remaining(), "store": store.summary()}
