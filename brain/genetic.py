"""Evolutionary alpha mining — breed better alphas from proven seeds.

Three complementary, NON-LLM techniques (so it runs free, offline, deterministically):

  1. parameter sweep   — wq_new's deterministic numeric variation: find the constants in
                         a winning expression and sweep them ±%, density scaled by
                         magnitude, always keeping the original.
  2. mutation          — worldquant-miner / Miasyster diagnosis-driven operator swaps
                         within a category (ts_rank↔ts_zscore↔ts_mean), neutralization
                         wrapping, window jitter, sign flip.
  3. crossover         — splice two parent expressions into a child.

A meta-controller (EXPLOIT / EXPLORE / RECOMBINE / SIMPLIFY) chooses which to apply based
on how the current population is trending — the autonomous "iteration brain".

Mutations are always passed back through the local validator (see mining.py) before they
cost a simulation slot.
"""
from __future__ import annotations

import itertools
import re

_NUM = re.compile(r"(?<![A-Za-z_])(\d+(?:\.\d+)?)(?![A-Za-z_])")

# Operators that are swap-compatible (same arity & shape) — mutation stays well-formed.
_SWAP_GROUPS = [
    {"ts_rank", "ts_zscore", "ts_mean", "ts_sum", "ts_std_dev", "ts_scale", "ts_av_diff"},
    {"rank", "zscore", "normalize", "scale"},
    {"group_rank", "group_zscore", "group_mean", "group_neutralize", "group_scale"},
    {"ts_delta", "ts_delay"},
    {"ts_corr", "ts_covariance"},
    {"add", "subtract"}, {"multiply", "divide"}, {"min", "max"},
]
_GROUP_FIELDS = ["subindustry", "industry", "sector", "market"]


# --- 1. deterministic parameter sweep (wq_new) -----------------------------
def _values_for(n: float, pct: float, magnitude_dense: bool) -> list:
    """Symmetric ±pct sweep around n; denser for large magnitudes; keeps original."""
    is_int = float(n).is_integer()
    span = max(1, round(abs(n) * pct))
    steps = 5 if (magnitude_dense and abs(n) > 20) else 3
    out = {n}
    for k in range(1, steps + 1):
        delta = span * k / steps
        for cand in (n - delta, n + delta):
            if cand <= 0:
                continue
            out.add(int(round(cand)) if is_int else round(cand, 4))
    return sorted(out)


def parameter_variations(expr: str, pct: float = 0.5, cap: int = 24) -> list[str]:
    """Sweep every numeric constant in `expr`. Reverse-sorted splicing avoids offset
    drift when substituting back into the string."""
    spans = [(m.start(), m.end(), float(m.group(1))) for m in _NUM.finditer(expr)]
    if not spans:
        return [expr]
    per_pos = [_values_for(n, pct, magnitude_dense=True) for *_, n in spans]
    variants: set[str] = set()
    for combo in itertools.product(*per_pos):
        s = expr
        for (start, end, _), val in sorted(zip(spans, combo), key=lambda x: -x[0][0]):
            sval = str(int(val)) if float(val).is_integer() else str(val)
            s = s[:start] + sval + s[end:]
        variants.add(s)
    variants.discard(expr)
    ordered = [expr] + sorted(variants)
    if len(ordered) <= cap:
        return ordered
    # prune values furthest-from-original first (keep diversity near the seed)
    return ordered[:cap]


# --- 2. mutation -----------------------------------------------------------
def mutate(expr: str, kinds: tuple[str, ...] = ("swap", "neutralize", "window", "flip")) -> list[str]:
    """Generate single-point mutations of a seed expression."""
    out: set[str] = set()
    toks = set(re.findall(r"[A-Za-z_]\w*", expr))

    if "swap" in kinds:
        for grp in _SWAP_GROUPS:
            present = toks & grp
            for src in present:
                for dst in grp - {src}:
                    out.add(re.sub(rf"\b{re.escape(src)}\b", dst, expr, count=1))

    if "neutralize" in kinds and "group_neutralize" not in toks:
        for g in _GROUP_FIELDS:
            out.add(f"group_neutralize({expr}, {g})")

    if "window" in kinds:
        for m in _NUM.finditer(expr):
            n = float(m.group(1))
            if n >= 2:  # treat as a window
                for nn in (max(2, int(n * 0.5)), int(n * 2)):
                    out.add(expr[:m.start()] + str(nn) + expr[m.end():])

    if "flip" in kinds:
        out.add(f"-({expr})" if not expr.strip().startswith("-") else expr.strip()[1:])

    out.discard(expr)
    return sorted(out)


# --- 3. crossover ----------------------------------------------------------
def crossover(a: str, b: str) -> list[str]:
    """Combine two parents into children — arithmetic blends and operator transplant."""
    kids = {
        f"add({a}, {b})",
        f"subtract({a}, {b})",
        f"ts_corr(rank({a}), rank({b}), 22)",
        f"multiply(rank({a}), rank({b}))",
    }
    return sorted(kids)


# --- meta-controller -------------------------------------------------------
def evolve(seeds: list[dict], operator: str | None = None,
           pop_cap: int = 60) -> list[str]:
    """Produce a next generation from scored seeds.

    `seeds`: list of {expression, sharpe} sorted best-first.
    `operator`: force a strategy, else auto-pick from the trajectory:
        EXPLOIT  — sweep params of the very best (population improving)
        EXPLORE  — mutate operators broadly (population stagnating)
        RECOMBINE— crossover top pairs (diverse but plateaued)
        SIMPLIFY — strip wrappers from over-fit deep expressions
    """
    if not seeds:
        return []
    exprs = [s["expression"] for s in seeds]
    sharpes = [abs(s.get("sharpe") or 0) for s in seeds]

    if operator is None:
        # crude trajectory read: if the top seed dominates, exploit; else explore/recombine
        spread = (max(sharpes) - min(sharpes)) if len(sharpes) > 1 else 0
        avg_len = sum(len(e) for e in exprs) / len(exprs)
        if avg_len > 90:
            operator = "SIMPLIFY"
        elif spread < 0.2:
            operator = "EXPLORE"
        elif len(exprs) >= 2:
            operator = "RECOMBINE"
        else:
            operator = "EXPLOIT"

    children: list[str] = []
    if operator == "EXPLOIT":
        children = parameter_variations(exprs[0])
    elif operator == "EXPLORE":
        for e in exprs[:5]:
            children += mutate(e)
    elif operator == "RECOMBINE":
        for a, b in itertools.combinations(exprs[:4], 2):
            children += crossover(a, b)
    elif operator == "SIMPLIFY":
        for e in exprs[:5]:
            # drop one outer wrapper if present
            m = re.match(r"^[a-z_]+\((.*)\)$", e.strip())
            if m:
                children.append(m.group(1))
            children += mutate(e, kinds=("swap",))

    # dedup, keep order, cap
    seen, ordered = set(), []
    for c in children:
        if c not in seen:
            seen.add(c)
            ordered.append(c)
    return ordered[:pop_cap]
