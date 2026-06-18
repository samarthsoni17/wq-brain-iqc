"""Alpha provenance / track-record (quantgpt-track-record pattern).

Cryptographically timestamp an alpha BEFORE you submit or present results, so you can later
prove to anyone (Prof Karsten, an investor) that the signal existed at a given time and was
not retrofitted. Canonicalize -> SHA-256 -> append a daily attestation row -> (optional)
GPG-signed Git commit, whose immutable timestamp is the clock.

Optional and off the hot path; standardised on SHA-256.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ATTEST_DIR = Path(__file__).resolve().parent.parent / "data" / "attestations"


def canonical(expression: str, settings: dict, metrics: dict | None = None) -> str:
    """Deterministic JSON of the alpha's identity (sorted keys, no whitespace drift)."""
    payload = {"expression": expression.strip(), "settings": settings,
               "metrics": metrics or {}}
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def signal_hash(expression: str, settings: dict, metrics: dict | None = None) -> str:
    return hashlib.sha256(canonical(expression, settings, metrics).encode()).hexdigest()


def attest(expression: str, settings: dict, metrics: dict | None = None,
           generator_id: str = "orin-brain-toolkit", gpg_sign: bool = False) -> dict:
    """Append a dated attestation row and optionally make a (signed) git commit."""
    ATTEST_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    row = {
        "attested_at": now.isoformat(),
        "signal_hash": signal_hash(expression, settings, metrics),
        "expression": expression.strip(),
        "universe": settings.get("universe"),
        "region": settings.get("region"),
        "delay": settings.get("delay"),
        "generator_id": generator_id,
    }
    day_file = ATTEST_DIR / f"{now.strftime('%Y-%m-%d')}.json"
    rows = json.loads(day_file.read_text()) if day_file.exists() else []
    rows.append(row)
    day_file.write_text(json.dumps(rows, indent=2))

    if gpg_sign:
        try:
            subprocess.run(["git", "add", str(day_file)], check=False)
            subprocess.run(["git", "commit", "-S", "-m",
                            f"attest {row['signal_hash'][:12]} {now.isoformat()}"], check=False)
        except Exception:
            pass  # provenance is best-effort
    return row


def verify(expression: str, settings: dict, expected_hash: str, metrics: dict | None = None) -> bool:
    """Re-hash and compare — lets a skeptic audit a published track record."""
    return signal_hash(expression, settings, metrics) == expected_hash
