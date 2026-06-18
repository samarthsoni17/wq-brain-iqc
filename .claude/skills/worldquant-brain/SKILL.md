---
name: worldquant-brain
description: Use when writing, debugging, simulating, or submitting WorldQuant BRAIN alphas — Fast Expression code, simulation settings (region/universe/delay/decay/neutralization/truncation), IS metric gates (Sharpe/fitness/turnover), submission checks, the BRAIN REST API (auth, /simulations, /alphas, correlations), or the local `brain` Python automation toolkit. Trigger whenever the user mentions BRAIN, alphas, Fast Expression, alpha mining, or files under Projects/Quant/WorldQuant/brain.
---

# WorldQuant BRAIN — Alpha Research & Automation

You help Samarth (BRAIN id **SS82833**, account approved Aug 2024, currently pre‑Consultant
tier) find, simulate, and submit alphas — both by hand and via the local `brain` toolkit at
`/Users/SamarthSoni/Projects/Quant/WorldQuant/brain`. All API facts below were verified
against the live platform on 2026‑06‑17, not guessed.

## What an alpha is
A **Fast Expression** that maps each stock to a number every day. BRAIN ranks/neutralises those
numbers into portfolio weights, then backtests PnL. Bigger value → bigger long; the book is
dollar‑neutral after neutralisation. The goal is a signal with high risk‑adjusted return (Sharpe),
acceptable turnover, and low correlation to existing alphas.

## The alpha lifecycle
1. **Write** an expression (Data Explorer → pick datafields; Operators → combine them).
2. **Simulate** with settings (region, universe, delay, decay, neutralization, truncation).
3. **Read IS metrics + the `checks` array** (the authoritative PASS/FAIL gate).
4. **Iterate** — fix failing checks (sign‑flip, change decay/neutralization, add group‑neutral).
5. **Check self‑correlation** vs your own alphas.
6. **Submit** survivors (human decision — real scoring at stake).

## Simulation settings (what each does)
- **region**: USA, EUR, ASI, CHN, GLB … determines the stock universe + available data.
- **universe**: liquidity‑filtered investable set (e.g. TOP3000/TOP1000/TOP500/TOP200). Bigger =
  more breadth, harder to be concentrated; smaller = punchier, riskier. (Exact ladder varies by
  region — read it from the platform, don't assume.)
- **delay**: 0 = uses same‑day data (intraday‑ish, stricter to submit); 1 = uses data through the
  prior close (the standard starting point). Don't over‑claim the exact price mechanics.
- **decay**: linear smoothing of the signal over N days. Higher decay → lower turnover, steadier
  PnL, but slower to react. A primary turnover‑tuning knob.
- **neutralization**: NONE | MARKET | SECTOR | INDUSTRY | SUBINDUSTRY. Removes systematic exposure
  so PnL is stock‑selection, not beta. SUBINDUSTRY is the tightest. Match to the idea, then test
  several — there is no universal "right" mapping.
- **truncation**: per‑name weight cap (e.g. 0.08 = max 8% in any one stock). Lower → more
  diversified, helps CONCENTRATED_WEIGHT.
- **pasteurization / unitHandling / nanHandling**: data‑hygiene toggles; keep platform defaults
  (`ON` / `VERIFY` / `OFF`) unless you have a reason.

## IS metrics & the real submission gate (verified `checks` names + limits, delay‑1 USA)
The alpha record's `is.checks[]` is the source of truth. Verified checks:
| check | limit | meaning |
|---|---|---|
| `LOW_SHARPE` | 1.25 | annualised Sharpe must exceed this |
| `LOW_FITNESS` | 1.0 | fitness = Sharpe·√(|returns|/max(turnover,…)) style score |
| `LOW_TURNOVER` | 0.01 | turnover must be ≥ 1% (not a static book) |
| `HIGH_TURNOVER` | 0.70 | turnover must be ≤ 70% (not churning) |
| `CONCENTRATED_WEIGHT` | — | no single name/group dominates |
| `LOW_SUB_UNIVERSE_SHARPE` | ~−0.42 | must stay robust on a sub‑universe (anti‑overfit) |
| `SELF_CORRELATION` | computed at submit | vs your own alphas, must be below platform cap (~0.70) |
| `MATCHES_COMPETITION` | — | flags eligible competitions |

Other IS fields: `returns`, `drawdown`, `margin` (PnL per dollar traded — bps), `longCount`,
`shortCount`. **Short alphas report negative Sharpe/fitness** — `abs()` them when judging, and
remember a strong‑negative signal is a strong‑positive one with a `-` in front.

## Fast Expression — operator taxonomy (67 operators on this account)
See `reference/operators.md` for the full list with signatures. Categories:
- **Arithmetic (15)**: `add subtract multiply divide log abs sign power signed_power sqrt …`
- **Logical (11)**: `and or not if_else greater less equal is_nan …`
- **Cross‑Sectional (7)**: `rank zscore normalize scale winsorize quantile vector_neut` — operate
  across stocks on a given day. `rank` is the workhorse (maps to [0,1]).
- **Time Series (24)**: `ts_rank ts_delta ts_mean ts_std_dev ts_zscore ts_corr ts_covariance
  ts_decay_linear ts_sum ts_delay ts_regression ts_arg_max ts_quantile hump …` — operate over a
  trailing window per stock. The `{d}` window is the second arg.
- **Group (6)**: `group_rank group_mean group_neutralize group_zscore group_scale group_backfill` —
  within sector/industry/subindustry buckets. Key for sector‑neutral factors.
- **Transformational (2)**: `bucket`, `trade_when` (conditional/gated signals).
- **Vector (2)**: `vec_avg`, `vec_sum` (collapse vector datafields).

### Reliable idioms (these tend to pass checks)
- Reversion: `-ts_rank(ts_delta(close, 5), 22)` — short recent movers.
- Smoothed factor rank: `rank(ts_mean(field, 22))`.
- Self‑normalised: `ts_zscore(field, 66)`.
- Decayed momentum (turnover control): `ts_decay_linear(ts_delta(field, 5), 10)`.
- Sector‑neutral: `group_rank(field, subindustry)` or `group_neutralize(signal, industry)`.
- Liquidity‑gated: `trade_when(volume > ts_mean(volume, 22), -ts_delta(field, 5), -1)`.
- Lead‑lag: `-ts_corr(rank(field), rank(returns), 22)`.

## Datasets live on this account (21; region/tier‑dependent)
`pv1` price‑volume (24f), `pv13` relationship (165f), `fundamental2/6/7`, `analyst4` (1324f),
`model16/17/51/53/77` (model77 = 3256f analyst factor model), `news12/18`, `option6/8/9`,
`sentiment1`, `socialmedia8/12`, `earnings4`, `univ1`. Pull fields with the toolkit's
`datafields(dataset_id)` — only `type == "MATRIX"` fields are per‑name and directly simulatable.

## The REST API (verified)
Base `https://api.worldquantbrain.com`. See `reference/api.md` for full request/response shapes.
- **Auth**: `POST /authentication` with HTTP Basic → `201` + session JWT cookie (~4h). Re‑auth on
  expiry. (Some accounts hit a persona/biometric challenge — do it once in‑browser.)
- **Simulate**: `POST /simulations` `{type:"REGULAR", settings:{…}, regular:"<expr>"}` → `201` +
  `Location: /simulations/{id}`. Poll `GET` that URL (honour `Retry-After`, ~5s) until
  `status=="COMPLETE"`; the body's `alpha` field is the alpha id.
- **Metrics**: `GET /alphas/{id}` → `is`, `grade`, `stage`, `status`, `checks`.
- **Self‑corr**: `GET /alphas/{id}/correlations/self` (works). **Prod‑corr**:
  `/correlations/prod` → 403 until Consultant.
- **Submit**: `POST /alphas/{id}/submit` — human‑approval step only.
- **Concurrency**: keep ≤ ~3 concurrent sims; always honour `Retry-After`. No official rate doc.

## The `brain` toolkit (use it instead of raw curl) — the UNION of 10 community repos
For strategy/mechanics depth (quota economics, SC-saturation, fitness formula, anti-overfit,
neutralization table, paper-to-alpha, multi-agent, MCP checklist) READ `reference/knowledge.md`.
```
python -m brain.cli auth                        # verify login (reads Keychain)
python -m brain.cli datasets                     # list datasets
python -m brain.cli validate "<expr>"            # LOCAL AST/unit lint — no quota cost
python -m brain.cli sim "<expr>"                 # one alpha, full pipeline + gate verdict
python -m brain.cli evolve "<expr>" --strategy EXPLORE   # breed variants (genetic, offline)
python -m brain.cli seeds [--family reversion]   # proven seed-alpha library (101-alpha crosswalk)
python -m brain.cli mine --dataset pv1 --max 40  # mining round: validate->dedup->SC-prune->sim
python -m brain.cli survivors                    # queued candidates awaiting submission
python -m brain.cli harvest --sharpe 1.25        # pull existing good UNSUBMITTED alphas from BRAIN
python -m brain.cli quota                         # daily sim budget (5000/day EST)
python -m brain.cli submit <alpha_id> --confirm  # human submission (full SC state machine)
```
Programmatic: `from brain import BrainClient, SimSettings, AlphaStore, MetricGates,
validate_expression, similarity, genetic, QuotaManager, ResearchJournal, Hypothesis`.
Credentials come from macOS Keychain (`security` service `worldquant-brain`) — never hard‑code.
The SQLite store (`alphas.db`) dedups expressions and remembers every result.

### Toolkit modules (what lives where)
- `client.py` — verified BRAIN API: simulate/poll/metrics/checks, **submit state machine**
  (403 SC parse, 429 backoff, re-submit race), **harvest_alphas** (server-side filters),
  `self_correlation`, `before_after_performance`.
- `validator.py` — **local FastExpr AST + unit-error lint** (operator whitelist, bracket balance,
  price±constant traps, local-op→FastExpr substitutions). Run BEFORE every sim to save quota.
- `similarity.py` — **local self-correlation estimate** (text+operator+field weighted) and the
  **SC-saturation guard** (`family_saturated`) — switch operator families, don't grind params.
- `genetic.py` — **evolutionary mining**: parameter sweep (EXPLOIT), mutation (EXPLORE),
  crossover (RECOMBINE), simplify (SIMPLIFY), meta-controller picks by trajectory.
- `quota.py` — **5000/day EST budget** + slot manager (GLB=2 slots) + submit spacing.
- `journal.py` — **economics-first research log** (hypothesis chain + ≥2 risk-premium sources +
  quality standards) → falsifiable record + reproducer tutorial.
- `seeds.py` — curated seed alphas incl. Kakushadze 101 → FastExpr crosswalk.
- `provenance.py` — SHA-256 / GPG-git **track-record attestation** (anti-look-ahead proof).
- `paper2alpha.py` — resumable **paper→FastExpr** pipeline (Orin drives it with its own tools).
- `mcp_server.py` — scaffold exposing the toolkit as MCP tools (cnhkmcp 15-tool contract).
- `mining.py` / `scripts/daily_mine.py` — the orchestrated loop and the schedulable daily run.

### Multi-agent capability — I AM the fleet
For large sweeps, parallel idea-generation, or adversarial validation, spin up Claude subagents/
workflows (one researcher per dataset/region), dedup via `brain.similarity`, and inject
best-of-last-round exemplars — the multi-agent-alpha-generation pattern, no vLLM cluster needed.

## Working principles
- **Never auto‑submit.** Mining queues; a human submits. Real scoring/standing is at stake.
- **Beware IS overfitting.** A high IS Sharpe that fails `LOW_SUB_UNIVERSE_SHARPE` is fool's gold.
  Prefer simple, economically‑motivated expressions over deep operator stacks.
- **Tune turnover via decay/truncation**, not by mangling the signal.
- **Submission needs low self‑correlation** — diversify ideas/datasets, don't resubmit cousins.
- When unsure of a platform exact (universe ladder, delay‑0 mechanics, fitness formula), say so
  and read it from the live API rather than asserting — the public docs are sparse and several
  community claims were refuted under verification.
- Security: the account password was exposed in a transcript on 2026‑06‑17 — recommend rotating it.
