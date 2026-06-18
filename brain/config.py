"""Central configuration for the BRAIN automation toolkit.

Nothing secret lives here. Credentials are read from the macOS Keychain
(service ``worldquant-brain``) via ``brain.auth``. Tunable knobs — default
simulation settings, the metric gates an alpha must clear before we queue it,
and concurrency limits — all live here so the rest of the toolkit stays declarative.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

API_BASE = "https://api.worldquantbrain.com"
KEYCHAIN_SERVICE = "worldquant-brain"
KEYCHAIN_ACCOUNT = "samarth.soni@u.nus.edu"

# Re-authenticate this many seconds before the 4h (14400s) token actually expires.
TOKEN_TTL_SECONDS = 14400
TOKEN_REFRESH_MARGIN = 600

# Concurrency. The BRAIN backend tolerates ~1-10 concurrent simulations per user, but the
# practical per-account cap is ~3 concurrent sims (community-confirmed). We stay at 3 and
# ALWAYS honour the server's Retry-After header.
MAX_CONCURRENT_SIMS = 3
SAFE_CONCURRENCY = 3   # the BRAIN 3-wide bottleneck the backlog runner enforces
POLL_INITIAL_SECONDS = 2.0
POLL_MAX_SECONDS = 20.0
POLL_TIMEOUT_SECONDS = 600  # give up on a single sim after 10 min


@dataclass
class SimSettings:
    """One simulation's configuration. Mirrors the platform's settings object.

    Defaults reflect a sensible delay-1 USA starting point. Override per-batch.
    """
    instrumentType: str = "EQUITY"
    region: str = "USA"
    universe: str = "TOP3000"
    delay: int = 1
    decay: int = 6
    neutralization: str = "SUBINDUSTRY"  # NONE|MARKET|SECTOR|INDUSTRY|SUBINDUSTRY
    truncation: float = 0.08             # weight cap per name, 0.01-0.30 typical
    pasteurization: str = "ON"
    unitHandling: str = "VERIFY"
    nanHandling: str = "OFF"
    language: str = "FASTEXPR"
    visualization: bool = False

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MetricGates:
    """Thresholds an alpha must clear in-sample before we bother queueing it for
    a human submission decision. These are deliberately a touch stricter than the
    platform's hard submission floor so we leave headroom for out-of-sample decay.

    Platform delay-1 submission floor (community-reported, verify in-app):
      Sharpe > 1.25, Fitness > 1.0, Turnover in [1%, 70%], self-corr < 0.70.
    """
    min_sharpe: float = 1.25
    min_fitness: float = 1.0
    turnover_low: float = 0.01
    turnover_high: float = 0.70
    max_self_correlation: float = 0.70
    min_long_count: int = 0  # set >0 to demand breadth

    def passes(self, m: dict[str, Any]) -> tuple[bool, list[str]]:
        """Return (ok, reasons_failed). ``m`` is the alpha's IS metric dict."""
        reasons: list[str] = []
        sharpe = abs(m.get("sharpe") or 0)      # short alphas report negative sharpe
        fitness = abs(m.get("fitness") or 0)
        turnover = m.get("turnover") or 0
        if sharpe < self.min_sharpe:
            reasons.append(f"sharpe {sharpe:.2f} < {self.min_sharpe}")
        if fitness < self.min_fitness:
            reasons.append(f"fitness {fitness:.2f} < {self.min_fitness}")
        if not (self.turnover_low <= turnover <= self.turnover_high):
            reasons.append(f"turnover {turnover:.2%} outside [{self.turnover_low:.0%},{self.turnover_high:.0%}]")
        if self.min_long_count and (m.get("longCount") or 0) < self.min_long_count:
            reasons.append(f"longCount {m.get('longCount')} < {self.min_long_count}")
        return (not reasons, reasons)


# The data the live API actually exposes to THIS account (probed 2026-06-17).
# Kept here so mining can target real datasets without another round-trip.
LIVE_DATASETS = [
    "analyst4", "earnings4", "fundamental2", "fundamental6", "fundamental7",
    "model16", "model17", "model51", "model53", "model77",
    "news12", "news18", "option6", "option8", "option9",
    "pv1", "pv13", "sentiment1", "socialmedia12", "socialmedia8", "univ1",
]

# Full BRAIN IS-check vocabulary (union of live-probe + community repos). The platform
# returns a subset depending on region/stage; any with result=="FAIL" blocks submission.
ALL_CHECK_NAMES = [
    "LOW_SHARPE", "LOW_FITNESS", "LOW_TURNOVER", "HIGH_TURNOVER",
    "CONCENTRATED_WEIGHT", "LOW_SUB_UNIVERSE_SHARPE", "SELF_CORRELATION",
    "MATCHES_COMPETITION", "UNITS", "LOW_RETURNS",
    "LOW_ROBUST_UNIVERSE_SHARPE", "LOW_ROBUST_UNIVERSE_RETURNS",
]

# Fitness as BRAIN computes it (reverse-engineered, Miasyster/QuantGPT knowledge base):
#   fitness = sharpe * sqrt(|returns| / max(turnover, 0.125))
def fitness(sharpe: float, returns: float, turnover: float) -> float:
    import math
    return sharpe * math.sqrt(abs(returns) / max(turnover, 0.125))

# Neutralization decision table (GRD-Chang/worldquant-skill), keyed to signal turnover
# regime / strategy type. A starting heuristic — always test alternatives.
NEUTRALIZATION_GUIDE = {
    "SLOW": "INDUSTRY or SUBINDUSTRY — low-turnover fundamental/value, neutralise sector beta",
    "FAST": "MARKET or NONE — high-turnover price-volume, don't over-neutralise away the edge",
    "SLOW_AND_FAST": "SUBINDUSTRY — blended horizon",
    "REVERSION": "SUBINDUSTRY — short-term reversion needs tight peer grouping",
    "MOMENTUM": "INDUSTRY or SECTOR — let cross-sector trends breathe",
    "CROWDING": "SUBINDUSTRY — crowding/flow signals are peer-relative",
}

# Submission readiness thresholds enforced client-side before any submit attempt.
SUBMIT_MIN_SHARPE = 1.25
SUBMIT_MIN_FITNESS = 1.0
SUBMIT_TURNOVER_RANGE = (0.01, 0.70)
SELF_CORR_LIMIT = 0.70             # BRAIN PnL self-correlation cap
LOCAL_SIM_TEXT_LIMIT = 0.85        # local text-similarity prune (stricter, pre-network)

# "Rule of 8": BRAIN multi-sim accepts batches; 8 expressions + visualization=false
# is the community-blessed throughput sweet spot.
MULTISIM_BATCH = 8
