"""BrainClient — the verified BRAIN API surface for automation.

Every method here was validated against the live API on 2026-06-17 with account
SS82833, EXCEPT ``submit`` (POST-only, intentionally not fired against junk) and
``prod_correlation`` (403 / Consultant-gated for this tier — handled gracefully).

Endpoint map (verified):
    POST /authentication                      -> 201 + session JWT cookie
    POST /simulations                         -> 201 + Location: /simulations/{sim_id}
    GET  /simulations/{sim_id}                -> {status, alpha, ...}; Retry-After while running
    GET  /alphas/{alpha_id}                   -> {is:{sharpe,fitness,...,checks[]}, grade, stage, status}
    GET  /alphas/{alpha_id}/correlations/self -> self-correlation vs your own alphas
    GET  /alphas/{alpha_id}/correlations/prod -> 403 unless Consultant
    GET  /operators                           -> 67 operators (this account)
    GET  /data-sets , /data-fields            -> dataset/field catalogue (paginated, has `count`)
    PATCH/POST /alphas/{id}                    -> set name/tags/color
    POST /alphas/{id}/submit                  -> submission (human-approval step)
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Any, Iterable

from . import config
from .auth import BrainSession
from .config import MetricGates, SimSettings

_IS_KEYS = ("sharpe", "fitness", "turnover", "returns", "drawdown",
            "margin", "longCount", "shortCount")


def _extract_before_after(body) -> dict:
    """Defensively pull before/after/change score from the (undocumented) response shape.
    The UI shows 'Delay-0 Score: Before / After / Change'. We search recursively for a
    dict carrying before+after (optionally change), preferring a 'score'/'delay0' container."""
    found = {"before": None, "after": None, "change": None}

    def walk(o):
        if isinstance(o, dict):
            keys = {k.lower(): k for k in o}
            if "before" in keys and "after" in keys:
                b, a = o[keys["before"]], o[keys["after"]]
                if isinstance(b, (int, float)) and isinstance(a, (int, float)):
                    ch = o.get(keys.get("change", ""), a - b)
                    found.update(before=b, after=a, change=ch)
                    return True
            for v in o.values():
                if walk(v):
                    return True
        elif isinstance(o, list):
            for v in o:
                if walk(v):
                    return True
        return False

    walk(body)
    return found


@dataclass
class SimResult:
    expression: str
    settings: dict[str, Any]
    sim_id: str | None = None
    alpha_id: str | None = None
    metrics: dict[str, Any] | None = None
    checks: list | None = None
    grade: str | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.alpha_id is not None and self.error is None


class BrainClient:
    def __init__(self, session: BrainSession | None = None, gates: MetricGates | None = None):
        self.s = session or BrainSession()
        self.gates = gates or MetricGates()

    # === catalogue =========================================================
    def operators(self) -> list[dict]:
        return self.s.get("/operators").json()

    def datasets(self, region="USA", delay=1, universe="TOP3000",
                 instrument="EQUITY", limit=50) -> list[dict]:
        r = self.s.get("/data-sets", params={
            "instrumentType": instrument, "region": region, "delay": delay,
            "universe": universe, "limit": limit, "offset": 0})
        return r.json().get("results", [])

    def datafields(self, dataset_id: str, region="USA", delay=1, universe="TOP3000",
                   instrument="EQUITY", limit=50, offset=0) -> dict:
        """One page of a dataset's fields. Response has `count` and `results`."""
        r = self.s.get("/data-fields", params={
            "instrumentType": instrument, "region": region, "delay": delay,
            "universe": universe, "dataset.id": dataset_id,
            "limit": limit, "offset": offset})
        return r.json()

    def all_datafields(self, dataset_id: str, **kw) -> list[dict]:
        """Page through every field in a dataset."""
        first = self.datafields(dataset_id, offset=0, **kw)
        out = list(first.get("results", []))
        total = first.get("count", len(out))
        offset = len(out)
        while offset < total:
            page = self.datafields(dataset_id, offset=offset, **kw)
            rows = page.get("results", [])
            if not rows:
                break
            out.extend(rows)
            offset += len(rows)
        return out

    # === simulation ========================================================
    def simulate_one(self, expression: str, settings: SimSettings | dict | None = None) -> SimResult:
        """Run a single alpha end-to-end: POST -> poll -> fetch metrics+checks."""
        st = settings.to_payload() if isinstance(settings, SimSettings) else (
            settings or SimSettings().to_payload())
        res = SimResult(expression=expression, settings=st)
        try:
            r = self._post_sim(st, expression)
            if r is None or r.status_code != 201:
                res.error = f"sim POST {getattr(r,'status_code','none')}: {getattr(r,'text','')[:160]}"
                return res
            loc = r.headers.get("Location")
            res.sim_id = loc.rstrip("/").split("/")[-1] if loc else None
            alpha_id = self._poll(loc)
            if not alpha_id:
                res.error = "no alpha id after polling"
                return res
            res.alpha_id = alpha_id
            self._attach_metrics(res)
        except Exception as e:  # noqa: BLE001 — surface any transport error per-alpha
            res.error = repr(e)
        return res

    def _post_sim(self, settings: dict, expression: str, max_retries: int = 5):
        """POST a simulation, transparently handling 429 / CONCURRENT_SIMULATION_LIMIT."""
        body = {"type": "REGULAR", "settings": settings, "regular": expression}
        for attempt in range(max_retries):
            r = self.s.post("/simulations", json=body)
            if r.status_code != 429:
                return r
            detail = ""
            try:
                detail = r.json().get("detail", "")
            except Exception:
                pass
            if "CONCURRENT_SIMULATION_LIMIT" in detail:
                time.sleep(30 * (attempt + 1))
            else:
                ra = r.headers.get("Retry-After")
                time.sleep((float(ra) + 1) if ra else 30 * (attempt + 1))
        return r

    def _poll(self, location: str) -> str | None:
        delay = config.POLL_INITIAL_SECONDS
        deadline = time.time() + config.POLL_TIMEOUT_SECONDS
        while time.time() < deadline:
            r = self.s.get(location)
            body = r.json()
            status = body.get("status")
            if status == "COMPLETE" or body.get("alpha"):
                return body.get("alpha")
            if status in ("ERROR", "FAILED", "FAIL"):
                return None
            ra = r.headers.get("Retry-After")
            time.sleep(float(ra) if ra else min(delay, config.POLL_MAX_SECONDS))
            delay = min(delay * 1.5, config.POLL_MAX_SECONDS)
        return None

    def _attach_metrics(self, res: SimResult) -> None:
        a = self.s.get(f"/alphas/{res.alpha_id}").json()
        iss = a.get("is", {}) or {}
        res.metrics = {k: iss.get(k) for k in _IS_KEYS}
        res.checks = iss.get("checks")
        res.grade = a.get("grade")

    def batch_simulate(self, expressions: Iterable[str],
                       settings: SimSettings | dict | None = None,
                       max_workers: int | None = None) -> list[SimResult]:
        """Concurrently simulate many expressions, honouring the concurrency cap."""
        workers = max_workers or config.MAX_CONCURRENT_SIMS
        results: list[SimResult] = []
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(self.simulate_one, e, settings): e for e in expressions}
            for f in as_completed(futs):
                results.append(f.result())
        return results

    # === evaluation ========================================================
    def evaluate(self, res: SimResult) -> tuple[bool, list[str]]:
        """Did this alpha clear our gates? Combines our thresholds with the
        platform's own checks array (the authoritative PASS/FAIL)."""
        if not res.ok or not res.metrics:
            return False, [res.error or "no metrics"]
        ok, reasons = self.gates.passes(res.metrics)
        # also respect platform checks that the gates don't cover
        for c in (res.checks or []):
            if c.get("name") in ("CONCENTRATED_WEIGHT", "LOW_SUB_UNIVERSE_SHARPE") \
                    and c.get("result") == "FAIL":
                ok = False
                reasons.append(f"{c['name']} FAIL")
        return ok, reasons

    # === alpha harvesting (server-side filtered) ===========================
    def harvest_alphas(self, sharpe_min: float = 1.25, fitness_min: float = 1.0,
                       turnover_min: float = 0.01, status: str = "UNSUBMITTED",
                       region: str | None = None, limit: int = 100) -> list[dict]:
        """List your existing alphas with server-side IS filters (WQ-Brain pattern).

        Note the '\\x1f' unit-separator joining IS/OS stage values — a non-obvious BRAIN
        query detail. Useful to pull already-good UNSUBMITTED alphas straight to the queue.
        """
        params = {
            "limit": limit, "offset": 0, "stage": "IS\x1fOS",
            "is.sharpe>": sharpe_min, "is.fitness>": fitness_min,
            "is.turnover>": turnover_min, "status": status,
            "order": "-is.sharpe", "hidden": "false",
        }
        if region:
            params["settings.region"] = region
        out: list[dict] = []
        offset = 0
        while True:
            params["offset"] = offset
            r = self.s.get("/users/self/alphas", params=params)
            if r.status_code != 200:
                break
            body = r.json()
            rows = body.get("results", [])
            out.extend(rows)
            if not body.get("next") or not rows:
                break
            offset += limit
        return out

    def team_id(self) -> str | None:
        r = self.s.get("/users/self/teams",
                       params={"status": "ACTIVE", "members.self.status": "ACCEPTED",
                               "order": "-dateCreated"})
        try:
            res = r.json().get("results", [])
            return res[0]["id"] if res else None
        except Exception:
            return None

    def before_after_performance(self, alpha_id: str, team: str | None = None,
                                 polls: int = 8) -> dict | None:
        """The team-lead's mandatory gate: how the MERGED equal-weight pool score changes
        if this alpha is added. Mirrors the UI 'Performance Comparison' (Delay-0 Score
        before/after/change). The endpoint computes async — empty 200 means 'pending', so
        we poll. Returns {before, after, change, raw} or None.

        409/400 'already submitted' -> returns {'already_submitted': True}.
        """
        team = team or self.team_id()
        if not team:
            return None
        url = f"/teams/{team}/alphas/{alpha_id}/before-and-after-performance"
        for _ in range(polls):
            r = self.s.get(url)
            if r.status_code in (400, 409) and "already" in r.text.lower():
                return {"already_submitted": True}
            if r.status_code == 200 and r.text.strip():
                try:
                    body = r.json()
                except Exception:
                    time.sleep(5); continue
                parsed = _extract_before_after(body)
                if parsed.get("after") is not None or parsed.get("change") is not None:
                    parsed["raw"] = body
                    return parsed
            time.sleep(6)  # computation pending; the UI shows a refresh spinner here
        return {"before": None, "after": None, "change": None, "pending": True}

    # === correlation & submission ==========================================
    def self_correlation(self, alpha_id: str) -> float | None:
        """Max self-correlation vs your own alphas. WQ-Brain: records[*][5] is the value;
        the platform also exposes it as the SELF_CORRELATION check. Returns max or None."""
        r = self.s.get(f"/alphas/{alpha_id}/correlations/self")
        if r.status_code != 200 or not r.text.strip():
            return None
        try:
            body = r.json()
            recs = body.get("records") or []
            vals = [row[5] for row in recs if isinstance(row, list) and len(row) > 5]
            return max(vals) if vals else 0.0
        except Exception:
            return None

    def prod_correlation(self, alpha_id: str) -> dict | None:
        """Production-pool correlation. 403/None at non-Consultant tier."""
        r = self.s.get(f"/alphas/{alpha_id}/correlations/prod")
        return r.json() if r.status_code == 200 else None

    def set_properties(self, alpha_id: str, name: str | None = None,
                       tags: list[str] | None = None, color: str | None = None) -> bool:
        body: dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if tags is not None:
            body["tags"] = tags
        if color is not None:
            body["color"] = color
        r = self.s.ensure().patch(f"{config.API_BASE}/alphas/{alpha_id}", json=body)
        return r.status_code in (200, 204)

    def submit(self, alpha_id: str, confirm: bool = False, max_retries: int = 3) -> dict:
        """Submit an alpha via the full BRAIN submission state machine.

        Guarded: nothing fires unless confirm=True (the scheduler only ever *queues*).
        Synthesised from Miasyster/QuantGPT + WQ-Brain submit flows:
          POST /alphas/{id}/submit
            201/200 -> poll GET /alphas/{id} for status ACTIVE or SELF_CORRELATION PASS
            403     -> parse is.checks SELF_CORRELATION {result,value,limit}; report
            429     -> backoff 30*(try+1) and retry
          GET /alphas/{id}/submit == 404  -> already submitted
          SC PASS but status still UNSUBMITTED -> re-POST (the known SC race)
        """
        if not confirm:
            return {"submitted": False, "reason": "confirm=False (dry run)"}

        for attempt in range(max_retries):
            r = self.s.post(f"/alphas/{alpha_id}/submit")
            if r.status_code == 429:
                time.sleep(30 * (attempt + 1))
                continue
            if r.status_code == 403:
                sc = self._self_corr_check(alpha_id)
                return {"submitted": False, "reason": "checks failed (likely SELF_CORRELATION)",
                        "self_correlation": sc, "status": 403}
            if r.status_code not in (200, 201):
                return {"submitted": False, "status": r.status_code, "body": r.text[:300]}

            # poll for terminal state
            for _ in range(12):
                a = self.s.get(f"/alphas/{alpha_id}").json()
                status = a.get("status")
                sc = self._self_corr_check(alpha_id, a)
                if status == "ACTIVE":
                    return {"submitted": True, "status": "ACTIVE", "self_correlation": sc}
                if sc and sc.get("result") == "FAIL":
                    return {"submitted": False, "reason": "SELF_CORRELATION FAIL",
                            "self_correlation": sc}
                if sc and sc.get("result") == "PASS" and status == "UNSUBMITTED":
                    break  # SC-pass-but-unsubmitted race -> re-POST on next attempt
                time.sleep(10)
        return {"submitted": False, "reason": "exhausted retries / SC pending"}

    def _self_corr_check(self, alpha_id: str, alpha: dict | None = None) -> dict | None:
        a = alpha or self.s.get(f"/alphas/{alpha_id}").json()
        for c in (a.get("is", {}) or {}).get("checks", []) or []:
            if c.get("name") == "SELF_CORRELATION":
                return {k: c.get(k) for k in ("result", "value", "limit")}
        return None
