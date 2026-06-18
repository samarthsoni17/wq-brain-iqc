# Cloud Routine Mission — IQC2026S2 autonomous alpha agent

This is the prompt a Claude Code **routine** (claude.ai/code cloud) runs each scheduled cycle.
It runs autonomously (no approval prompts), on your Max plan, in an ephemeral container that
clones this repo fresh each run. **You MUST commit state back at the end** or it's lost.

## Environment (set in the routine's cloud environment, NOT in this file)
- Network access: **Custom** → Allowed domains must include `api.worldquantbrain.com`
- Env vars (Vault/environment): `BRAIN_EMAIL`, `BRAIN_PASSWORD`, and policy knobs:
  - `SUBMIT_POLICY` = `off` (default, never submit) | `accretive` (submit only if score Δ≥+50) |
    `grind` (submit best good alpha for personal points, bounded by `MAX_TEAM_DROP`)
  - `MAX_TEAM_DROP` = max allowed team-score decrease for `grind` mode (e.g. `50`)
- Repo: this one, with **Allow unrestricted branch pushes** enabled (so state commits to `main`).

## Each run, do exactly this:

### 1. Setup
```bash
cd <repo>
pip install -q requests
python3 -m brain.cli auth         # verifies BRAIN_EMAIL/BRAIN_PASSWORD from env
```

### 2. Observe (cheap, do first)
- `python3 -m brain.cli track-os`     # refresh OS performance of submitted alphas
- `python3 -m brain.cli quota`        # daily sim budget
- `python3 -m brain.cli backlog`      # queue state
- Read `HANDOVER-2026-06-17.md` (tail) for prior state + the established findings.
- Check standing: GET /competitions/IQC2026S2 (team rank).

### 3. Mine + research (BOUNDED — this is a Max-usage cycle, keep it tight)
- Spawn a SMALL fleet (≤4 agents) for ONE focused, NOVEL orthogonal idea family not yet exhausted
  (see HANDOVER "definitive findings": value/quality/PEAD/analyst/options/momentum/lottery/overnight/
  issuance/Cei/composites/vector_neut are ALL exhausted — best orthogonal Sharpe ~1.20, can't pass IS).
  Only pursue genuinely new angles (new datasets if consultant unlocks them, new operator idioms,
  cross-sectional constructions). If nothing new, SKIP mining and just monitor — do not burn the cycle
  re-grinding the known-exhausted space.
- Validate locally (`brain.cli validate`), enqueue, drain (`brain.cli run --cap 3`), gate.

### 4. Gate every IS-passer (all 7 checks PASS, Sharpe>1.25, Fit>1, turnover 15-35%)
- self-corr: GET /alphas/{id}/check (poll) → need < 0.70
- score Δ: GET /teams/P48N1kP/alphas/{id}/before-and-after-performance → score.after - score.before

### 5. Submit — STRICTLY per `SUBMIT_POLICY` (autonomous, so be disciplined)
- `off`  → never submit; queue survivors + report. (Default.)
- `accretive` → submit ONLY if grade≥AVERAGE AND self-corr<0.7 AND score Δ≥+50. Max 1/run.
- `grind` → if no accretive one exists, submit the genuinely-good (grade≥AVERAGE, self-corr<0.7)
  alpha with the LEAST-NEGATIVE Δ, but ONLY if its team drop ≤ `MAX_TEAM_DROP`. Max 1/day.
  (This banks ~2k personal pts toward consultant; never submit if drop > MAX_TEAM_DROP.)
- After any submit: verify status=ACTIVE; record it.

### 6. Persist state (CRITICAL — ephemeral container)
```bash
git add -A
git commit -m "cloud cycle <UTC time>: <what happened>"
git push    # to main (needs unrestricted branch push)
```
- Append a one-line summary to HANDOVER-2026-06-17.md so the next run has continuity.

### 7. Report
- Write a concise run summary (what was mined, gated, submitted, current standings) as the session
  output and in `data/digests/cloud-<date>.json`.

## Guardrails (do not violate)
- NEVER submit if `SUBMIT_POLICY=off` or if a submit would exceed the policy's gates.
- NEVER re-grind the exhausted orthogonal space — only genuinely new angles, else just monitor.
- Honour BRAIN rate limits (pace GETs; the runner already handles 429/Retry-After + 3-wide cap).
- The competition ends 2026-06-22; daily window resets 07:00 UTC.
