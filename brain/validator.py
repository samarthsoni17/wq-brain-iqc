"""Local pre-flight FastExpr validator — catch errors BEFORE spending a sim slot.

This is the single biggest quota-saver in the whole toolkit. The BRAIN daily
simulation budget is finite (~5000/day, see config); submitting an expression with
unbalanced parens, an unknown operator, or a dimensional/unit error wastes a slot and
~minutes of wall-clock to get back a FAIL you could have known locally in microseconds.

Synthesised from: worldquant-miner gen2 (`fast_expr_ast.py` + `compiler_knowledge.json`
operator-scope/event-input checks), Miasyster/QuantGPT (`_WQ_UNIT_PATTERNS` unit-error
lint + `_WQ_REPLACEMENTS` local→FastExpr substitution + `_WQ_REMOTE_ONLY_OPS` arity),
and multi-agent-alpha-generation (offline expression evaluator / well-formedness).

Three layers, cheapest first:
  1. structural  — bracket balance, comma/operator sanity
  2. lexical     — every function call must be a known BRAIN operator
  3. semantic    — unit-error & event-input anti-pattern lint (warnings, not hard fails)
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

_OPERATORS_JSON = Path(__file__).resolve().parent.parent / "data" / "operators.json"

# Fallback whitelist if data/operators.json is absent (the 67 live-verified operators).
_FALLBACK_OPS = {
    "abs","add","densify","divide","inverse","log","max","min","multiply","power",
    "reverse","sign","signed_power","sqrt","subtract","and","equal","greater",
    "greater_equal","if_else","is_nan","less","less_equal","not","not_equal","or",
    "normalize","quantile","rank","scale","vector_neut","winsorize","zscore",
    "group_backfill","group_mean","group_neutralize","group_rank","group_scale",
    "group_zscore","days_from_last_change","hump","kth_element","last_diff_value",
    "ts_arg_max","ts_arg_min","ts_av_diff","ts_backfill","ts_corr","ts_count_nans",
    "ts_covariance","ts_decay_linear","ts_delay","ts_delta","ts_mean","ts_product",
    "ts_quantile","ts_rank","ts_regression","ts_scale","ts_std_dev","ts_step",
    "ts_sum","ts_zscore","bucket","trade_when","vec_avg","vec_sum",
}

# Operators that are CROSS-SECTIONAL — they collapse the time axis. Wrapping a raw
# event/sparse field in one of these without a ts_* carrier is a common silent failure;
# the ts_* form is usually what BRAIN expects (worldquant-miner compiler_knowledge map).
_EVENT_INPUT_TS_MAP = {
    "rank": "ts_rank", "zscore": "ts_zscore", "scale": "ts_scale",
    "sum": "ts_sum", "mean": "ts_mean", "delta": "ts_delta",
}

# Local-only / sugar operators people write that BRAIN does NOT have — map to FastExpr.
_REPLACEMENTS = {
    "tanh": "sign(x)*signed_power(abs(x),0.5)   # no native tanh; approximate",
    "sigmoid": "rank(x)                          # bounded monotone proxy",
    "ema": "ts_decay_linear(x, d)               # exponential≈linear decay",
    "stddev": "ts_std_dev(x, d)",
    "correlation": "ts_corr(x, y, d)",
    "covariance": "ts_covariance(x, y, d)",
    "decay_linear": "ts_decay_linear(x, d)",
    "delay": "ts_delay(x, d)",
    "delta": "ts_delta(x, d)",
    "sma": "ts_mean(x, d)",
    "stdev": "ts_std_dev(x, d)",
    "product": "ts_product(x, d)",
    "ts_min": "ts_quantile(x, d) low / kth_element",
    "ts_max": "ts_quantile(x, d) high / kth_element",
    "ts_argmax": "ts_arg_max(x, d)",
    "ts_argmin": "ts_arg_min(x, d)",
}

_IDENT = re.compile(r"[A-Za-z_]\w*")
_CALL = re.compile(r"([A-Za-z_]\w*)\s*\(")


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)      # hard — would FAIL on BRAIN
    warnings: list[str] = field(default_factory=list)    # likely problems / unit risks
    suggestions: list[str] = field(default_factory=list) # fix hints

    def __bool__(self) -> bool:
        return self.ok


def load_operators() -> set[str]:
    try:
        ops = json.load(open(_OPERATORS_JSON))
        return {o["name"] for o in ops}
    except Exception:
        return set(_FALLBACK_OPS)


class FastExprValidator:
    """Validate a Fast Expression string without touching the network."""

    def __init__(self, operators: set[str] | None = None,
                 known_fields: set[str] | None = None):
        self.operators = operators or load_operators()
        # known_fields is optional — BRAIN has thousands; if provided we can flag typos.
        self.known_fields = known_fields
        # group args + a few built-in datafields that are not "operators"
        self.builtins = {
            "close","open","high","low","volume","vwap","returns","cap","adv20",
            "sharesout","subindustry","industry","sector","market","country",
            "true","false",
        }

    def validate(self, expr: str) -> ValidationResult:
        errors: list[str] = []
        warnings: list[str] = []
        suggestions: list[str] = []

        # multi-statement FastExpr: validate each non-empty line/statement
        body = expr.strip()
        if not body:
            return ValidationResult(False, ["empty expression"])

        # 1. STRUCTURAL — bracket balance
        if body.count("(") != body.count(")"):
            errors.append(f"unbalanced parentheses: {body.count('(')} '(' vs {body.count(')')} ')'")
        if body.count("[") != body.count("]"):
            errors.append("unbalanced square brackets")
        # trailing operator / empty call
        if re.search(r"\(\s*\)", body):
            warnings.append("empty call '()' — operator with no arguments")
        if re.search(r"[+\-*/,]\s*$", body):
            errors.append("expression ends on a dangling operator/comma")

        # 2. LEXICAL — function calls must be known operators
        for m in _CALL.finditer(body):
            name = m.group(1)
            if name in self.operators or name in self.builtins:
                continue
            if name in _REPLACEMENTS:
                errors.append(f"'{name}' is not a BRAIN operator")
                suggestions.append(f"{name}(…) → {_REPLACEMENTS[name]}")
            else:
                errors.append(f"unknown operator '{name}(' — not in the {len(self.operators)} BRAIN operators")

        # optional datafield typo check
        if self.known_fields is not None:
            for tok in set(_IDENT.findall(body)):
                if tok in self.operators or tok in self.builtins:
                    continue
                # token immediately followed by '(' is a call, already checked
                if re.search(rf"\b{re.escape(tok)}\s*\(", body):
                    continue
                if tok.isidentifier() and not tok.isupper() and tok not in self.known_fields \
                        and not tok.isdigit():
                    warnings.append(f"datafield '{tok}' not found for this region/universe — typo or wrong dataset?")

        # 3. SEMANTIC — unit-error & dimensional anti-patterns (Miasyster _WQ_UNIT_PATTERNS)
        # 3a. price ± bare constant (units mismatch: price has $ units, constants don't)
        for pm in re.finditer(r"\b(close|open|high|low|vwap|cap)\b\s*[+\-]\s*(\d+(\.\d+)?)\b", body):
            warnings.append(
                f"unit risk: '{pm.group(0)}' adds a bare constant to a price field — "
                f"BRAIN unit-checking may FAIL. Use a ratio/rank or ts_* transform instead.")
        # 3b. close/ts_delay(close,N) - 1 style raw return (often a units/again-price trap)
        if re.search(r"close\s*/\s*ts_delay\s*\(\s*close", body):
            suggestions.append("raw 'close/ts_delay(close,N)' return → prefer 'returns' or ts_delta on a ratio")
        # 3c. cross-sectional op wrapping a likely sparse/event field without ts_ carrier
        for cs, ts in _EVENT_INPUT_TS_MAP.items():
            if re.search(rf"\b{cs}\s*\(\s*[a-z]\w*event", body, re.I):
                suggestions.append(f"event/sparse input under '{cs}(' — consider '{ts}(' or wrap in ts_backfill(...)")

        ok = not errors
        return ValidationResult(ok, errors, warnings, suggestions)


# module-level convenience
_default = None


def validate_expression(expr: str) -> ValidationResult:
    global _default
    if _default is None:
        _default = FastExprValidator()
    return _default.validate(expr)


def is_valid(expr: str) -> bool:
    return validate_expression(expr).ok
