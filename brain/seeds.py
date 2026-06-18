"""Seed alpha library — proven idioms + Kakushadze-101 FastExpr translations.

A curated, ready-to-simulate corpus to bootstrap mining and to feed the genetic engine as
high-quality parents. Sources: WorldQuant alpha-examples, the Kakushadze "101 Formulaic
Alphas" crosswalk (WQ-Brain `arxiv.txt`/`from_arxiv`), Brainiac/worldquant-miner idioms,
and our own live-tested expressions. Each entry is valid Fast Expression for delay-1 equity.

These are STARTING POINTS, not submittable as-is — sweep params, neutralize, and validate.
"""
from __future__ import annotations

# (expression, family, one-line economic rationale)
SEED_ALPHAS = [
    # --- reversion / short-term mean reversion -----------------------------
    ("-ts_rank(ts_delta(close, 5), 22)", "reversion", "recent movers revert (behavioral overreaction)"),
    ("-ts_delta(close, 5)", "reversion", "raw 5d price change reverts"),
    ("rank(-ts_corr(close, volume, 10))", "reversion", "price-volume divergence reverts"),
    ("-ts_rank((close - ts_mean(close, 20)) / ts_std_dev(close, 20), 10)", "reversion", "z-score reversion"),
    # --- momentum ----------------------------------------------------------
    ("ts_rank(ts_delta(close, 22), 66)", "momentum", "intermediate momentum persists (underreaction)"),
    ("rank(ts_mean(returns, 22))", "momentum", "trailing return trend"),
    ("group_rank(ts_delta(close, 22), industry)", "momentum", "industry-relative momentum"),
    # --- volume / liquidity ------------------------------------------------
    ("-rank(volume / ts_mean(volume, 22))", "liquidity", "volume spikes precede reversal"),
    ("trade_when(volume > ts_mean(volume, 22), -ts_delta(close, 5), -1)", "liquidity", "liquidity-gated reversion"),
    ("rank(adv20 / cap)", "liquidity", "turnover/illiquidity premium"),
    # --- volatility --------------------------------------------------------
    ("-rank(ts_std_dev(returns, 22))", "volatility", "low-vol anomaly: low vol outperforms"),
    ("ts_zscore(ts_std_dev(returns, 22), 252)", "volatility", "vol regime relative to own history"),
    # --- fundamental / value (needs fundamental dataset fields) ------------
    ("ts_zscore(cashflow_op / cap, 60)", "value", "operating cash-flow yield, normalized"),
    ("group_rank(-pe_ratio, subindustry)", "value", "cheap-vs-peers value"),
    ("rank(ebit / enterprise_value)", "value", "earnings yield (EV-based)"),
    # --- analyst / estimate revisions (analyst4 / model17) -----------------
    ("ts_delta(rank(eps_estimate_mean), 5)", "analyst", "earnings-estimate revision momentum"),
    ("rank(eps_estimate_revision_up - eps_estimate_revision_down)", "analyst", "revision breadth"),
    # --- news / sentiment (news12 / sentiment1 / socialmedia) --------------
    ("ts_decay_linear(rank(news_sentiment), 5)", "sentiment", "news sentiment, decayed"),
    ("ts_rank(social_buzz, 22)", "sentiment", "social attention factor"),
    # --- 101-alpha style translations (Kakushadze) -------------------------
    ("rank(ts_arg_max(signed_power((returns < 0) ? ts_std_dev(returns,20) : close, 2), 5))",
     "alpha101", "Alpha#1: conditional-vol argmax rank"),
    ("-1 * ts_corr(rank(open), rank(volume), 10)", "alpha101", "Alpha#6/#2 style: open-volume corr"),
    ("-1 * ts_delta(close, 1) * rank(ts_std_dev(close, 20))", "alpha101", "vol-scaled 1d reversal"),
    ("rank(ts_corr(vwap, volume, 6))", "alpha101", "vwap-volume corr (informed flow)"),
    ("(close - open) / ((high - low) + 0.001)", "alpha101", "intraday position-in-range"),
    ("-1 * ts_rank(ts_corr(rank(high), rank(volume), 5), 5)", "alpha101", "high-volume corr decay"),
]


def expressions(family: str | None = None) -> list[str]:
    if family is None:
        return [e for e, _, _ in SEED_ALPHAS]
    return [e for e, fam, _ in SEED_ALPHAS if fam == family]


def families() -> list[str]:
    return sorted({fam for _, fam, _ in SEED_ALPHAS})
