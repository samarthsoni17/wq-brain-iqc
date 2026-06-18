# BRAIN Automation Toolkit

A small, **verified** Python toolkit for finding, simulating, and submitting
[WorldQuant BRAIN](https://platform.worldquantbrain.com) alphas — plus a Claude skill
(`worldquant-brain`) that makes the assistant fluent in the platform.

> Every API shape was validated against the live platform (account **SS82833**) on
> 2026‑06‑17. Credentials are read from the macOS Keychain — never stored in code.

This toolkit is the **union of 10 community BRAIN repos** (worldquant-miner, Miasyster/QuantGPT,
GRD-Chang/worldquant-skill, WQ-Brain, wq_new, Brainiac, multi-agent-alpha-generation,
FinanceMCP-Alpha, quantgpt-track-record, rnikitin/QuantGPT) — every distinctive feature merged,
nothing duplicated. Strategy/mechanics depth lives in the Claude skill's `reference/knowledge.md`.

## Layout
```
brain/                 # the toolkit package
  config.py            # settings, metric gates, FULL check vocab, fitness formula, neut table
  auth.py              # Keychain creds + self-refreshing session + persona/biometric flow
  client.py            # BrainClient: simulate/poll/metrics/checks, submit STATE MACHINE,
                       #   harvest_alphas (server-side filters), correlations, before/after-perf
  validator.py         # LOCAL FastExpr AST + unit-error lint (save quota before simulating)
  similarity.py        # LOCAL self-correlation estimate + SC-saturation family guard
  genetic.py           # evolutionary mining: param-sweep / mutate / crossover / simplify
  quota.py             # 5000/day EST budget + 8-slot (GLB=2) concurrency + submit spacing
  journal.py           # economics-first research log (hypothesis + risk-premium sources)
  seeds.py             # seed-alpha library incl. Kakushadze 101 -> FastExpr crosswalk
  provenance.py        # SHA-256 / GPG-git track-record attestation (anti-look-ahead)
  paper2alpha.py       # resumable paper -> FastExpr pipeline (Orin-driven, provider-agnostic)
  mcp_server.py        # scaffold: expose toolkit as MCP tools (cnhkmcp 15-tool contract)
  store.py             # SQLite alpha library (dedup + history)
  mining.py            # generate(+evolve) -> validate -> SC-prune -> quota -> simulate -> persist
  cli.py               # `python -m brain.cli …`
scripts/daily_mine.py  # schedulable daily mining run (rotates datasets, writes digests)
data/                  # cached operators.json, datasets, repo_extractions.json, digests, quota.json
alphas.db              # created at runtime — your private alpha library
```

## Setup
```bash
pip3 install -r brain/requirements.txt          # just `requests`
# credentials already in Keychain (service `worldquant-brain`); to (re)store:
security add-generic-password -a "samarth.soni@u.nus.edu" -s worldquant-brain -w "<pwd>" -U
python3 -m brain.cli auth                        # verify
```

## Everyday use
```bash
python3 -m brain.cli datasets                              # what data is available
python3 -m brain.cli validate "close + 5"                  # LOCAL lint (free, catches unit traps)
python3 -m brain.cli seeds --family reversion              # proven starting expressions
python3 -m brain.cli sim "-ts_rank(ts_delta(close,5),22)"  # test one alpha end-to-end
python3 -m brain.cli evolve "<expr>" --strategy EXPLORE    # breed variants (offline genetic)
python3 -m brain.cli mine --dataset pv1 --max 40           # mine a batch, persist survivors
python3 -m brain.cli harvest --sharpe 1.25                 # pull existing good alphas from BRAIN
python3 -m brain.cli quota                                 # daily budget check
python3 -m brain.cli survivors                             # review queued candidates
python3 -m brain.cli submit <alpha_id> --confirm           # YOU submit (never automated)
```

## Continuous factory harness (backlog_submitter + fleet + PLAN)
Two complementary engines (full design in the skill's `reference/harness.md`):

- **Exploitation — `scripts/auto_cycle.py`** (launchd, every 45 min, zero Claude tokens):
  seed PLAN → `improve` (breed genetic variants of our best alphas) → `run` (drain the
  backlog_submitter at the BRAIN 3-wide cap) → `track-os`. Install via
  `scripts/com.samarth.brain.autocycle.plist`.
- **Exploration — the `/loop`** (Orin, every 30-45 min): read what finished, judge what's
  saturated, spawn a NEW-family agent fleet that enqueues candidates, refill the PLAN, and
  queue submission candidates for human approval.

The **`backlog_submitter`** (a WAL-mode SQLite queue) is the single bottleneck: many agents
`enqueue` candidates; the deterministic `runner` drains exactly 3 at a time (BRAIN's limit),
local-validating and dedup'ing first so no quota is wasted. Agents never poll BRAIN or wait in
prose — they write structured rows and exit. **Nothing is ever auto-submitted.**

```bash
python3 -m brain.cli plan --seed     # seed/show the strategy backlog
python3 -m brain.cli enqueue -- "<expr>" --agent X --why "..."   # agents add candidates
python3 -m brain.cli run             # drain the 3-wide bottleneck once
python3 -m brain.cli improve         # breed variants of our best (deterministic)
python3 -m brain.cli backlog         # queue state
python3 -m brain.cli track-os        # refresh OS performance of submitted alphas
python3 scripts/auto_cycle.py        # one full deterministic heartbeat
```

(`scripts/daily_mine.py` + its plist remain as a simpler dataset-rotation alternative.)

## Design rules
- **Human‑in‑the‑loop submission.** Mining queues; you submit.
- **Dedup everything.** The store skips expression+settings combos already simulated.
- **Be polite to the API.** ≤3 concurrent sims, always honour `Retry-After`.
- **No secrets in code.** Keychain only. Rotate the password (it was transcript‑exposed 2026‑06‑17).
- Check that automated use is consistent with BRAIN's Terms of Service.
```
```
