"""Local self-correlation / dedup estimate — avoid wasting submissions BRAIN will reject.

BRAIN blocks an alpha whose PnL correlates > ~0.70 with one you've already submitted,
but it only tells you AFTER you spend a submission attempt. This module estimates that
locally from the *expression text* so we never queue a near-duplicate.

Synthesised from: Miasyster/QuantGPT (`alpha_tracker.compute_similarity`: weighted
0.5·text + 0.3·operator-Jaccard + 0.2·field-Jaccard on normalized expressions, plus the
"SC saturation" insight), multi-agent-alpha-generation (alpha-aware TF-IDF tokenizer:
functions + operators + fields + num_<n> tokens; operator-usage Jaccard), and
worldquant-miner (permutation-invariant placeholder normalization for template dedup).

Text similarity is a PROXY for PnL correlation — good enough to prune obvious cousins
cheaply; the platform's PnL check remains authoritative at submit time.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from .validator import load_operators

_OPS = load_operators()
_TOKEN = re.compile(r"[A-Za-z_]\w*|\d+(?:\.\d+)?")
_NUM = re.compile(r"^\d+(?:\.\d+)?$")


def tokenize(expr: str) -> dict[str, set]:
    """Split a FastExpr into operator / field / numeric token sets (alpha-aware)."""
    ops: set[str] = set()
    fields: set[str] = set()
    nums: set[str] = set()
    for t in _TOKEN.findall(expr):
        if _NUM.match(t):
            nums.add(f"num_{t}")
        elif t in _OPS:
            ops.add(t)
        else:
            fields.add(t)
    return {"ops": ops, "fields": fields, "nums": nums}


def normalize_expression(expr: str) -> str:
    """Canonicalise whitespace and numeric literals so trivially-different expressions
    (e.g. window 20 vs 22, spacing) hash closer together. Numbers → '#'."""
    e = re.sub(r"\s+", "", expr.strip().lower())
    e = re.sub(r"\d+(?:\.\d+)?", "#", e)
    return e


def _jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def similarity(expr_a: str, expr_b: str) -> float:
    """Weighted text/operator/field similarity in [0,1]. ~Proxy for PnL correlation."""
    na, nb = normalize_expression(expr_a), normalize_expression(expr_b)
    text = SequenceMatcher(None, na, nb).ratio()
    ta, tb = tokenize(expr_a), tokenize(expr_b)
    op_j = _jaccard(ta["ops"], tb["ops"])
    fld_j = _jaccard(ta["fields"], tb["fields"])
    return 0.5 * text + 0.3 * op_j + 0.2 * fld_j


def max_similarity(expr: str, catalog: list[str]) -> tuple[float, str | None]:
    """Highest similarity of `expr` against an existing catalog of expressions."""
    best, who = 0.0, None
    for other in catalog:
        s = similarity(expr, other)
        if s > best:
            best, who = s, other
    return best, who


def is_too_similar(expr: str, catalog: list[str], threshold: float = 0.85) -> bool:
    """Drop candidates whose text-similarity to anything already submitted exceeds the
    threshold. Default 0.85 (stricter than BRAIN's ~0.70 PnL cap, because text-sim
    under-estimates true PnL correlation for same-family signals)."""
    return max_similarity(expr, catalog)[0] >= threshold


# --- SC saturation guard (Miasyster insight) -------------------------------
def operator_family(expr: str) -> frozenset[str]:
    """The set of *carrier* operators that defines an alpha's 'family'. Per the SC
    Saturation Rule, a family saturates at ~3-5 ACTIVE alphas before self-correlation
    blocks all further window/field/neutralization tweaks — only a NEW family unlocks
    more. Use this to diversify mining, not just dedup."""
    carriers = {"ts_decay_linear", "ts_av_diff", "ts_rank", "ts_zscore", "ts_corr",
                "ts_regression", "group_rank", "group_neutralize", "rank", "trade_when"}
    return frozenset(tokenize(expr)["ops"] & carriers)


def family_saturated(expr: str, accepted_exprs: list[str], cap: int = 4) -> bool:
    """True if this expression's operator family already has `cap` accepted alphas —
    a signal to switch operator families rather than keep tweaking parameters."""
    fam = operator_family(expr)
    if not fam:
        return False
    count = sum(1 for e in accepted_exprs if operator_family(e) == fam)
    return count >= cap
