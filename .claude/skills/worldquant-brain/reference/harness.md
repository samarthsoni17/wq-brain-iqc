# The continuous alpha-factory harness (backlog_submitter + fleet + PLAN)

The synthesis no single repo had: a deeply-orchestrated, token-efficient system where many agents
generate alphas, a single bottleneck queue serialises BRAIN's 3-concurrent-sim limit, and the loop
keeps itself fed. Two engines, complementary:

```
  EXPLOITATION (launchd, pure Python, 0 tokens)        EXPLORATION (/loop, Orin, intelligent)
  scripts/auto_cycle.py  every ~45 min                 every 30-45 min:
    1. seed PLAN if empty                                1. read finished results + OS + PLAN
    2. improve.py: best alphas -> genetic variants       2. apply judgement: what worked? what's
    3. runner.drain_once: simulate @ 3-wide                 saturated? which families are open?
    4. ostrack: refresh OS of submitted alphas           3. spawn a NEW-family fleet (Workflow)
                                                          4. update + REFILL the PLAN
            \                                            /  5. queue submission candidates (human-gated)
             \                                          /
              v                                        v
        ┌──────────────────────────────────────────────────┐
        │  backlog_submitter  (SQLite `backlog` table)       │  <- the single bottleneck
        │  agents enqueue rows; runner drains 3-at-a-time     │
        └──────────────────────────────────────────────────┘
```

## Why this shape (the design contract)
- **Tokens are spent only on generation + judgement.** Validation, dedup, simulation, polling,
  OS tracking, persistence are all pure Python. Agents NEVER poll BRAIN or wait in prose — they
  write structured rows and exit. This is what makes it "organised, predictable, token-efficient
  rather than up in the air in natural language."
- **One bottleneck, honoured exactly.** `runner.drain_once(cap=3)` is the only thing that talks to
  `/simulations`. BRAIN allows 3 concurrent sims/account → the runner enforces 3. Everything else
  (dozens of agents) just queues. Quota (5000/day EST) is enforced by `QuotaManager`.
- **Exploit + explore split.** launchd compounds what already works (genetic variants of our best,
  deterministically). The /loop reaches into NEW operator families (the SC-saturation escape).

## The components (all in `brain/`)
- `backlog_submitter.py:BacklogSubmitter` — the queue. `enqueue()`, atomic `claim(n)`,
  `complete()/fail()`, `results_for(agent_id)`, `requeue_stale_claims()`. WAL-mode SQLite so the
  runner and many enqueuers coexist.
- `runner.py` — drains the queue at the 3-wide cap; local-validate → dedup → simulate → record.
  `drain_once()` for a /loop or launchd tick; `daemon()` to run forever.
- `improve.py` — deterministic exploitation: `gather_best()` (store survivors + BRAIN harvest,
  ranked by realized-OS-then-IS Sharpe) → genetic variants → validate → enqueue. Honours the
  SC-saturation family guard so it doesn't breed a tapped-out family.
- `plan.py:Plan` — the strategy backlog (`data/plan.json` + rendered `PLAN.md`). `next_todo(n)`,
  `needs_refill()`, `add()`, `update()`. Seeded toward UNSATURATED families.
- `ostrack.py:OSTracker` — longitudinal OS snapshots: `osISSharpeRatio`, `is.selfCorrelation`,
  and realized OS Sharpe computed from the PnL recordset split at `os.startDate`.
- `scripts/auto_cycle.py` — the launchd heartbeat that wires improve+drain+ostrack together.
- `scripts/com.samarth.brain.autocycle.plist` — launchd job, `StartInterval` 2700s (45 min).

## The /loop cycle protocol (what Orin does each 30-45 min tick)
Run this as the loop body (e.g. `/loop 40m run a brain mining cycle`). Each tick:
1. **Observe** — `python -m brain.cli backlog` (what the fleet/runner finished), `brain.cli
   survivors`, `brain.cli track-os`, `brain.cli plan`. Read the digests, don't re-derive.
2. **Judge** — which strategies produced gate-passers? Which families are SC-saturated
   (`similarity.family_saturated`)? Which PLAN items are done/dead/promising? Update the PLAN
   (`plan.update(id, status=..., best_sharpe=...)`).
3. **Refill if low** — if `plan.needs_refill()`, ADD 3-5 new strategy directions (new dataset ×
   family × economic hypothesis) so the fleet never starves. This is the key to "keep feeding".
4. **Spawn a fleet** — launch a Workflow: one agent per top-PLAN direction. Each agent: reads the
   real datafields for its dataset (`fields_from_dataset`), writes K economically-motivated
   Fast Expressions, locally `validate`s them, and `enqueue`s survivors with a one-line hypothesis.
   Agents return structured candidate lists — NOT prose, NOT simulations.
5. **Let the runner drain** — `python -m brain.cli run` (or rely on the launchd daemon). The 3-wide
   bottleneck does the simulating; results land back on the backlog rows and in the store.
6. **Queue submissions (human-gated)** — surface gate-passing, low-self-correlation,
   new-family survivors for Samarth to `submit --confirm`. NEVER auto-submit.
7. **Schedule the next tick** (ScheduleWakeup ~1800-2400s) and write a one-line PLAN note so the
   next cycle has continuity.

## Fleet workflow skeleton (one agent per open PLAN direction)
```js
// phase 'Generate' — each agent turns a PLAN strategy into enqueued candidates
parallel(plan_directions.map(d => () => agent(
  `Strategy ${d.id}: ${d.title} on dataset ${d.dataset}, neutralization ${d.neutralization}.
   Hypothesis: ${d.hypothesis}. Pull real MATRIX datafields for ${d.dataset}, write 6-10
   single-mechanism Fast Expressions testing this, run \`python -m brain.cli validate\` on each,
   and \`python -m brain.cli enqueue -- "<expr>" --agent ${d.id} --why "<one-line>"\` for the valid
   ones. Avoid the reversion×volume family (already saturated). Return the enqueued expressions.`,
  {label: `gen:${d.id}`, schema: CANDIDATES_SCHEMA})))
```
The runner (launchd or a follow-up `brain.cli run`) then drains what the fleet enqueued.

## Guardrails (carried from the repos)
- Local validate before every sim (saves quota); honour `Retry-After` + 429 backoff.
- Submit ≤1/day, human-confirmed; rank by before/after score desc, self-corr asc.
- Diversify by MECHANISM (new operator family) — params alone hit the SC wall at ~3-5 ACTIVEs.
- `requeue_stale_claims()` every drain so a crashed runner doesn't strand rows.

## CLI quick reference (the structured interface agents/Orin use)
```
brain.cli plan [--seed] [--done <id>]      # the strategy backlog
brain.cli enqueue -- "<expr>" --agent X --why "..."   # agents add candidates (note the `--`)
brain.cli run [--cap 3] [--max-rows N]     # drain the bottleneck once
brain.cli backlog [--agent X]              # queue state + an agent's results
brain.cli improve                          # deterministic: breed variants of our best
brain.cli track-os [<alpha_id>...]         # refresh OS performance
```
Note: expressions starting with `-` must follow a literal `--` so argparse doesn't read them as flags.
