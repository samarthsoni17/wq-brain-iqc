# BRAIN deep knowledge — the union of 10 community repos

Distilled from worldquant-miner, Miasyster/QuantGPT, GRD-Chang/worldquant-skill, WQ-Brain,
wq_new, Brainiac, multi-agent-alpha-generation, FinanceMCP-Alpha, quantgpt-track-record.
Operational facts cross-checked against our live API probe (2026-06-17). Use this as the
strategy/mechanics layer; `api.md` is the wire layer; `operators.md` is the vocabulary.

## Operational economics (don't get penalty-boxed)
- **~5000 simulations/day**, counted in **EST (UTC−5)**; warn at 4000. (`brain.quota.QuotaManager`)
- **8 concurrent slots**; a **GLB-region sim consumes 2**. Practical safe cap **3 concurrent**.
- **~1 submission/day** is the realistic high-quality cadence; order by score then submit one.
- **0.5s spacing** between submit calls; **re-auth every ~200 calls** in long check loops.
- **Rule of 8**: multi-sim batches of exactly 8 expressions + `visualization=false` = throughput
  sweet spot. Always run a **100%-pass local validation** before a batch (`brain.validator`).
- Token lasts ~4h. 429 with `detail` containing `CONCURRENT_SIMULATION_LIMIT` → back off
  `30·(try+1)`; generic 429 → honour `Retry-After`.

## The full IS-check vocabulary (any FAIL blocks submission)
`LOW_SHARPE` (1.25) · `LOW_FITNESS` (1.0) · `LOW_TURNOVER` (0.01) · `HIGH_TURNOVER` (0.70) ·
`CONCENTRATED_WEIGHT` · `LOW_SUB_UNIVERSE_SHARPE` · `SELF_CORRELATION` (≤0.70, computed at
submit) · `MATCHES_COMPETITION` · `UNITS` · `LOW_RETURNS` · `LOW_ROBUST_UNIVERSE_SHARPE` ·
`LOW_ROBUST_UNIVERSE_RETURNS`. Parse each via the `is.checks[]` array, never assume.

## Fitness, exactly
`fitness = sharpe · sqrt(|returns| / max(turnover, 0.125))` (`brain.config.fitness`). So fitness
rewards return-per-turnover: a 1.25-Sharpe alpha can still fail `LOW_FITNESS` if turnover is high
relative to returns (we saw exactly this on the live test). **To raise fitness, cut turnover
(more decay / higher truncation) before touching the signal.**

## The Self-Correlation Saturation Rule (Miasyster — strategic gold)
Each **operator family** (e.g. `ts_decay_linear`, `ts_av_diff`, a `rank()` template) **saturates
at ~3–5 ACTIVE alphas** before self-correlation >0.70 blocks every further variant. Window
tweaks, field swaps, and neutralization changes within the same family do NOT unlock more — only
a **genuinely new operator family** does. Implication for scaling a book:
- Don't grind 20 variants of one idea; you'll get ~4 in, then a wall.
- `brain.similarity.family_saturated()` flags when to switch families.
- Diversify by *mechanism*, not by *parameter*.

## Local pre-flight gates (save the quota) — run in this order
1. **Dedup** vs the store (`already_tested`).
2. **AST/lint validate** (`brain.validator`): bracket balance, operator whitelist (the 67),
   unit-error patterns (price ± bare constant; `close/ts_delay(close,N)−1`), local-only-op
   substitutions (`ema→ts_decay_linear`, `sigmoid→rank`, `stddev→ts_std_dev`, …).
3. **Local self-correlation estimate** (`brain.similarity`): weighted 0.5·text + 0.3·operator-
   Jaccard + 0.2·field-Jaccard; drop >0.85 (stricter than BRAIN's 0.70 PnL cap because text-sim
   under-estimates true correlation). Only THEN spend a simulation.

## Unit-error / dimensional traps (the `UNITS` check)
BRAIN tracks units. Common silent failures:
- Adding a **bare constant to a price** (`close + 5`) — mismatched units → `UNITS` FAIL.
- Raw `close/ts_delay(close,N) − 1` returns — prefer the `returns` field or a ratio.
- A **cross-sectional op** (`rank`,`zscore`) wrapping a **sparse/event field** with no `ts_*`
  carrier — wrap in `ts_backfill(...)` or use the `ts_` form. (worldquant-miner event-input map.)

## Neutralization decision table (worldquant-skill) — and the decay trap
`brain.config.NEUTRALIZATION_GUIDE`. Heuristic by regime: SLOW/fundamental → INDUSTRY/SUBINDUSTRY;
FAST/price-volume → MARKET/NONE; REVERSION/CROWDING → SUBINDUSTRY; MOMENTUM → INDUSTRY/SECTOR.
**The neutralization-decay trap:** an alpha can look great raw and collapse to ~0 IR once
sub-industry neutralization is applied during scoring. **Fix:** build neutralization INTO the
template (`group_neutralize(signal, industry)`, `group_rank(signal, subindustry)`) so what you
test is what gets scored. Always force neutralization ≠ NONE for robustness.

## Anti-overfitting battery (Miasyster anti_overfit + rolling_validator)
- **Placebo / permutation test**: shuffle the factor *within each date*; the real IC must beat the
  95th percentile of permuted ICs. If it doesn't, the signal is noise dressed as alpha.
- **IC decay / time-shift**: lag the signal 5/10/20 days; graceful decay = real, cliff = leak/luck.
- **Walk-forward**: rolling-window IS/OS; consistency over windows > one fat backtest.
- **Sub-universe robustness**: BRAIN's own `LOW_SUB_UNIVERSE_SHARPE`/`LOW_ROBUST_*` checks — treat
  a pass on the full universe but fail on sub-universe as **overfit, discard**.
- Prefer **simple, economically-motivated** expressions; deep operator stacks overfit IS.

## Operator-diversity quota (avoid operator exhaustion)
LLMs and naive miners over-use `ts_rank`/`ts_sum`/arithmetic. The unmined edge is in
**conditional/non-linear space**: `trade_when`, `if_else`, `bucket`, `ts_regression`,
`vector_neut`, `group_*`. Enforce a diversity quota in generation; `brain.genetic` mutates across
swap-families to push into under-used operators.

## Economics-first research discipline (worldquant-skill — the Karsten-grade bit)
Every idea logs an **economic hypothesis** before metrics: a 3–5 step causal chain + **≥2 named
risk-premium sources** (information asymmetry / behavioral bias / market friction / risk
compensation / liquidity provision) + regime + horizon. Quality standards per round:
`atom_structure` (single dataset), `economic_interpretability` (one-sentence why), 
`no_linear_combination`, `single_mechanism`. This makes the log falsifiable research, not a metric
dump. Tooling: `brain.journal.ResearchJournal` + `Hypothesis`. Final summary = a reproducer's
tutorial (turning points / success path / failure lessons / reusable rules).

## Evolutionary mining (worldquant-miner + Miasyster + wq_new) — `brain.genetic`
- **EXPLOIT**: deterministic ±% **parameter sweep** of the best seed (density scales with
  magnitude; always keep the original).
- **EXPLORE**: operator **mutation** within swap-families + neutralization wrap + window jitter +
  sign-flip (a strong-negative Sharpe is a strong-positive alpha negated).
- **RECOMBINE**: **crossover** two parents (arithmetic blend, rank-correlation, operator transplant).
- **SIMPLIFY**: strip an outer wrapper from over-deep expressions.
- Meta-controller picks the strategy from the population's trajectory (improving→EXPLOIT,
  stagnating→EXPLORE, plateaued-diverse→RECOMBINE, bloated→SIMPLIFY).
- Advanced (roadmap): hierarchical Thompson-sampling bandit over region→strategy→operator with
  "neural personas" (GA over creativity/risk/complexity), BFS/DFS breadth-vs-depth framing.

## Paper-to-alpha (Brainiac) — methodology to wire when you want it
Resumable filesystem-state-machine pipeline (each stage gated by a checkpoint file, free
crash-resume): **parse PDF→markdown** (LlamaParse / readability+html2text) → **distill strategy
JSON** (taxonomy + risk-premium tag) → **pick datasets** (RAG over the field catalogue) → **write
FastExpr** with a **dual-grounded prompt** (inject BOTH the operator reference AND a popularity-
annotated field catalogue, hard rule: *no invented variables*) → **classify neutralization** via a
data-domain→axis prior. Scaffold: `brain.paper2alpha` (interface stub). I (Orin/Claude) can run
this loop directly using my own tools — read a paper, draft expressions, validate locally,
simulate — no external LLM keys required.

## Multi-agent orchestration (multi-agent-alpha-generation) — I am the fleet
Rather than a SLURM/vLLM cluster, use Claude's own subagents/workflows: N parallel "alpha
researcher" agents, each an isolated signal book; aggregate via a **correlation matrix** +
**diversification score** (`brain.similarity`); inject **best-of-last-round exemplars** as few-shot;
**ticker-anonymize** to avoid memorization/look-ahead; **softmax-by-Sharpe** capital/attention
reallocation. The CORE dialogue-collapse metric and competitive/deception mode are research-grade
extras.

## MCP capability checklist (cnhkmcp / FinanceMCP / Miasyster 15-tool server)
A BRAIN MCP server (scaffold `brain.mcp_server`) should expose, at minimum:
`validate_alpha_expressions`, `create_multiSim` (Rule of 8), `check_multisimulation_status`
(≥5-min polling), `get_multisimulation_result`, `get_alpha_details`, `get_alpha_pnl`,
`get_alpha_yearly_stats`, `check_correlation`, `get_SimError_detail`, `get_operators`. For a
multi-tenant HTTP MCP, inject each user's BRAIN cookie via a **per-request header** (FinanceMCP
X-token pattern) instead of a shared secret. The FinanceMCP local Alpha-101 implementations are a
useful **golden-reference oracle** to unit-test our validator against.

## Provenance / track record (quantgpt-track-record) — optional
Canonicalize an alpha record (expression + settings + metrics) → SHA-256 → append a daily
attestation row → optional GPG-signed Git commit. Git's commit timestamp becomes a cryptographic
clock proving a signal existed **before** go-live — defeating look-ahead/retrofit claims when you
later show results to Prof Karsten or an investor. Scaffold: `brain.provenance`.

## Submission state machine (Miasyster + WQ-Brain) — `brain.client.submit`
`POST /alphas/{id}/submit` → 201/200 then poll `GET /alphas/{id}` for `status==ACTIVE` or
SELF_CORRELATION PASS; **403** → parse `is.checks` SELF_CORRELATION `{result,value,limit}`; **429**
→ backoff `30·(try+1)`; `GET …/submit == 404` → already submitted; **SC PASS but still
UNSUBMITTED** → re-POST (the known race). Rank candidates by `before-and-after-performance` score
(this account has `BEFORE_AND_AFTER_PERFORMANCE_V2`) desc, self-correlation asc; submit one.
