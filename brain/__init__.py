"""brain — a small, verified automation toolkit for the WorldQuant BRAIN platform.

Public surface:
    from brain import BrainClient, BrainSession, SimSettings, MetricGates, AlphaStore

All API shapes were validated against the live platform (account SS82833) on
2026-06-17. Credentials are read from the macOS Keychain, never from code.
"""
from .auth import BrainSession, BrainAuthError
from .client import BrainClient, SimResult
from .config import SimSettings, MetricGates, LIVE_DATASETS
from .store import AlphaStore
from .validator import FastExprValidator, validate_expression, is_valid
from .similarity import similarity, max_similarity, is_too_similar, family_saturated
from .quota import QuotaManager, SlotManager
from .journal import ResearchJournal, Hypothesis
from .backlog_submitter import BacklogSubmitter
from .ostrack import OSTracker
from .plan import Plan, Strategy
from .improve import improve
from . import genetic

__all__ = [
    "BrainSession", "BrainAuthError", "BrainClient", "SimResult",
    "SimSettings", "MetricGates", "LIVE_DATASETS", "AlphaStore",
    "FastExprValidator", "validate_expression", "is_valid",
    "similarity", "max_similarity", "is_too_similar", "family_saturated",
    "QuotaManager", "SlotManager", "ResearchJournal", "Hypothesis", "genetic",
    "BacklogSubmitter", "OSTracker", "Plan", "Strategy", "improve",
]
