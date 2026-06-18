# BRAIN Toolkit — Holistic Capability Ledger

> The single reference we keep coming back to: **what we HAVE** (exhaustive, with the file it
> lives in) vs **what we had the OPTION to take** (the per-repo extraction report, appended below).
> Generated 2026-06-17. Raw per-repo agent data: `data/repo_extractions.json`.
> Your live account history: `data/my_alpha_history.json` (50 tried, 3 ACTIVE — see bottom note).

---

# PART 1 — EVERYTHING WE CURRENTLY HAVE

Format: **capability** — `file:symbol` — one-line note.

## A. Authentication & session
- Keychain credential read (no plaintext) — `auth.py:_keychain_password` — macOS `security` vault.
- Self-refreshing session (4h token, re-auth on expiry) — `auth.py:BrainSession.ensure`.
- HTTP Basic → 201 → JWT cookie flow — `auth.py:BrainSession._login` — live-verified.
- Persona / biometric ("inquiry") challenge handling — `auth.py:_login` — surfaces the /persona URL.
- Verb helpers carrying the cookie — `auth.py:BrainSession.get/post`.

## B. BRAIN REST API client (verified wire shapes)
- One-shot simulate → poll → metrics — `client.py:BrainClient.simulate_one`.
- 429 / `CONCURRENT_SIMULATION_LIMIT` backoff on submit — `client.py:_post_sim`.
- Retry-After-honoring poll w/ exponential backoff + timeout — `client.py:_poll`.
- IS metric + `checks[]` extraction — `client.py:_attach_metrics`.
- Concurrent batch simulation (ThreadPool) — `client.py:batch_simulate`.
- Gate evaluation (our thresholds + platform checks) — `client.py:evaluate`.
- Operator catalogue fetch — `client.py:operators` (67 live).
- Dataset catalogue fetch — `client.py:datasets`.
- Datafield fetch + full pagination — `client.py:datafields` / `all_datafields`.
- **Alpha harvesting** w/ server-side IS filters (`\x1f` stage sep) — `client.py:harvest_alphas`.
- Team id lookup — `client.py:team_id`.
- **Before/after marginal-performance score** — `client.py:before_after_performance`.
- Self-correlation (records[*][5] max) — `client.py:self_correlation`.
- Prod-correlation (Consultant-gated, graceful 403) — `client.py:prod_correlation`.
- Alpha property PATCH (name/tags/color) — `client.py:set_properties`.
- **Full submission state machine** (403 SC parse, 429 backoff, SC-pass-but-unsubmitted re-POST,
  404=already-submitted) — `client.py:submit` + `_self_corr_check`.

## C. Local pre-flight validation (saves quota — no network)
- FastExpr AST/structural check (bracket balance, dangling ops) — `validator.py:FastExprValidator.validate`.
- Operator whitelist (the 67 live ops, loaded from `data/operators.json`) — `validator.py:load_operators`.
- Local-only-op → FastExpr substitution map (ema→ts_decay_linear, sigmoid→rank, …) — `validator.py:_REPLACEMENTS`.
- Unit-error / dimensional lint (price ± bare constant; close/ts_delay−1) — `validator.py` semantic layer.
- Event/sparse-field → ts_* carrier suggestions — `validator.py:_EVENT_INPUT_TS_MAP`.
- Optional datafield typo check — `validator.py` (when `known_fields` supplied).
- Convenience: `validate_expression`, `is_valid` — `validator.py`.

## D. Local self-correlation / dedup (avoid wasted submissions)
- Weighted text+operator+field similarity (0.5/0.3/0.2) — `similarity.py:similarity`.
- Alpha-aware tokenizer (ops / fields / num_<n>) — `similarity.py:tokenize`.
- Expression normalization (numbers→#) — `similarity.py:normalize_expression`.
- Max-similarity vs a catalog + prune gate — `similarity.py:max_similarity` / `is_too_similar`.
- **SC-saturation family guard** (~3–5 per family) — `similarity.py:operator_family` / `family_saturated`.

## E. Evolutionary mining (offline, free, deterministic)
- Deterministic parameter sweep (±%, magnitude-scaled density) — `genetic.py:parameter_variations`.
- Operator mutation within swap-families — `genetic.py:mutate` (swap/neutralize/window/flip).
- Crossover of two parents — `genetic.py:crossover`.
- Meta-controller (EXPLOIT/EXPLORE/RECOMBINE/SIMPLIFY by trajectory) — `genetic.py:evolve`.

## F. Quota & concurrency economics
- 5000/day-EST budget counter (persisted, warns at 4000) — `quota.py:QuotaManager`.
- Submit daily-limit + count — `quota.py:QuotaManager.can_submit/record_submit`.
- Slot manager (8 slots, GLB=2 cost) — `quota.py:SlotManager`.
- Submit spacing (0.5s) — `quota.py:SlotManager.submit_gate`.
- Re-auth-every-N-calls constant — `quota.py:REAUTH_EVERY_CALLS`.

## G. Persistence / memory
- SQLite alpha library w/ dedup (sig = hash(expr+settings)) — `store.py:AlphaStore`.
- Record results + full checks + grade — `store.py:record_result`.
- Status transitions (queued/submitted/rejected) — `store.py:set_status`.
- Survivors query (gate-passing, unsubmitted, best Sharpe) — `store.py:survivors`.
- Summary counts — `store.py:summary`.
- Daily quota state — `data/quota.json`; mining digests — `data/digests/`.

## H. Research discipline (Karsten-grade)
- Economics-first 3-record journal (session/round/final) — `journal.py:ResearchJournal`.
- Hypothesis object (mechanism chain + ≥2 risk-premium sources) — `journal.py:Hypothesis`.
- Quality-standards gate (atom_structure / interpretability / single_mechanism) — `journal.py:QUALITY_STANDARDS`.

## I. Knowledge & seeds
- 67 operators w/ signatures — `data/operators.json` + skill `reference/operators.md`.
- 21 live datasets — `data/datasets_usa_d1.json`.
- Seed-alpha library incl. Kakushadze-101 → FastExpr crosswalk — `seeds.py:SEED_ALPHAS`.
- Full check vocabulary (12) — `config.py:ALL_CHECK_NAMES`.
- Fitness formula `sharpe*sqrt(|ret|/max(turnover,.125))` — `config.py:fitness`.
- Neutralization decision table — `config.py:NEUTRALIZATION_GUIDE`.
- Metric gates (Sharpe/fitness/turnover) — `config.py:MetricGates`.
- Deep strategy doc (quota, SC-saturation, unit traps, anti-overfit, neut-decay trap, paper-to-alpha,
  multi-agent, MCP checklist, submission state machine) — skill `reference/knowledge.md`.
- Verified API wire shapes — skill `reference/api.md`.

## J. Provenance / track-record
- SHA-256 canonical alpha hash — `provenance.py:signal_hash`.
- Dated attestation rows + optional GPG-git commit — `provenance.py:attest`.
- External verification — `provenance.py:verify`.

## K. Paper-to-alpha (RAG ideation)
- Resumable filesystem-checkpoint pipeline — `paper2alpha.py:run`.
- Verbatim prompt contracts (distill / dual-grounded codegen / neutralization) — `paper2alpha.py`.
- Data-domain → neutralization prior — `paper2alpha.py:DOMAIN_NEUTRALIZATION`.
- Orin-driven default (no external LLM keys needed).

## L. MCP exposure
- 12/15-tool contract scaffold (validate/multiSim/status/result/details/pnl/corr/operators/…) — `mcp_server.py:BrainTools` + `TOOLS`.

## M. Orchestration & CLI
- Mining pipeline: generate(+genetic)→dedup→validate→SC-prune→quota→simulate→persist — `mining.py:mine`.
- Template families (8 idioms × fields × windows) — `mining.py:TEMPLATES` / `expand_templates`.
- Dataset field puller (MATRIX type) — `mining.py:fields_from_dataset`.
- CLI: auth, datasets, validate, sim, evolve, seeds, mine, survivors, harvest, quota, submit — `cli.py`.
- Schedulable daily run (dataset rotation, digests, never auto-submits) — `scripts/daily_mine.py`.
- launchd plist (optional; `/loop`+fleet preferred for discovery) — `scripts/com.samarth.brain.daily.plist`.

## N. Multi-agent capability
- Claude subagents/workflows as the "researcher fleet" (one per dataset/family), dedup via
  `similarity.py`, exemplar injection — documented in skill; driven live by Orin.

## O. Continuous factory harness (backlog_submitter + fleet + PLAN)
- Central bottleneck queue (WAL SQLite, atomic claim, agent results) — `backlog_submitter.py:BacklogSubmitter`.
- Deterministic 3-wide drain engine (validate→dedup→sim→record) — `runner.py:drain_once` / `daemon`.
- Self-improvement: scrape best alphas → genetic variants → enqueue (SC-saturation guarded) — `improve.py:improve` / `gather_best`.
- Strategy PLAN backlog (JSON source + rendered PLAN.md), refill detection — `plan.py:Plan` / `Strategy`.
- OS performance tracking (osISSharpeRatio, selfCorrelation, realized-OS-Sharpe-from-PnL) — `ostrack.py:OSTracker`.
- launchd heartbeat (seed→improve→drain→track-os every 45min) — `scripts/auto_cycle.py` + `com.samarth.brain.autocycle.plist`.
- The /loop cycle protocol (observe→judge→refill PLAN→spawn fleet→drain→queue submissions) — skill `reference/harness.md`.
- CLI: plan, enqueue, run, backlog, improve, track-os — `cli.py`.
- Note (verified 2026-06-17): at this tier BRAIN serves only IS PnL via the recordset (IS window
  2019-2023; os.startDate 2024-01-01 not in recordset), so realized-OS-Sharpe stays None until the
  platform populates the `os` block; selfCorrelation IS captured (your 3 ACTIVE: 0.68/0.67/0.69).

---

# PART 2 — WHAT WE HAD THE OPTION TO TAKE (per-repo extraction report)

_Auto-generated from `data/repo_extractions.json` — port recommendation, API techniques, and
unique innovations for each of the 10 repos. This is the menu we chose from; Part 1 is what made
it onto the plate. Re-generate by re-running the snippet at the end of this section._



################################################################################
# QuantGPT
################################################################################
PORT RECOMMENDATION: Treat QuantGPT as essentially OFF-TARGET for the BRAIN union skill/toolkit — it shares the 'Quant'
      name but contains zero BRAIN/alpha-mining functionality. Port only three generic ingestion/RAG
      building blocks, and only as inspiration/templates rebuilt on current libraries: (1)
      GitRepoScrapper's notebook->markdown-with-<div>-stripping corpus builder, useful for turning
      example-alpha/tutorial notebooks into a knowledge corpus; (2) the readability+html2text 'site
      -> clean per-section markdown' crawl recipe for ingesting BRAIN docs or research-paper HTML
      into a paper-to-alpha RAG; (3) the chunking/retrieval defaults (header-aware '## ' splitting,
      top_k≈20, similarity_cutoff≈0.73, tree_summarize, lazy persist-and-load index). Do NOT port
      any LlamaIndex/LangChain/Chainlit code verbatim (deprecated APIs, hardcoded creds). Source all
      actual BRAIN API, FastExpr, genetic-mining, validation, correlation/dedup, and orchestration
      capabilities from other repos — this one provides none of them.

API TECHNIQUES:

UNIQUE INNOVATIONS:
  * Header-aware markdown chunking that splits on '\n## ' (H2 boundaries) instead of fixed-size windows,
      keeping documentation sections semantically intact for retrieval.
  * Notebook-corpus RAG builder that strips <div>...</div> DataFrame HTML outputs from nbconvert
      markdown before indexing (GitRepoScrapper) — a clean trick for ingesting example-heavy quant
      notebooks.
  * Secret-URL-gated Scrapy crawl that only follows links containing a private membership token, to
      scrape a paywalled docs site into markdown.


################################################################################
# worldquant-skill
################################################################################
PORT RECOMMENDATION: Port the three research-journaling templates (session_metadata / round_NNNN / final_summary)
      wholesale into the union skill's persistence layer — they are the standout asset: economics-
      first, falsifiable, merge-on-update YAML/MD schemas with anti-overfit quality_standards and a
      reproducer-tutorial final report. From factor_backtest, lift the operational rules into the
      toolkit's simulation runner: enforce exactly-8 batching, visualization=false, the
      neutralization decision table, >=5-min poll interval, the 40-minute zombie-sim circuit breaker
      with re-auth-and-resubmit, and the validate->get_SimError_detail->check
      get_operators->fix->re-validate (no-blind-retry) recovery loop. Adopt the
      knowledge_base_search 4-mode ripgrep RAG taxonomy and per-snippet citation enforcement as a
      zero-embedding fallback, but supply your own Resources/ content (the repo ships none). Do NOT
      depend on cnhkmcp; instead use its referenced tool list (validate_alpha_expressions,
      create_multiSim, check_multisimulation_status, get_multisimulation_result, get_alpha_details,
      get_alpha_pnl, get_alpha_yearly_stats, check_correlation, get_SimError_detail, get_operators)
      as a capability checklist for your own BRAIN API client. Skip everything else (no code to
      mine).

API TECHNIQUES:
  - Polling discipline: check_multisimulation_status() at >=5-10 min intervals; explicitly forbid high-
      frequency polling (<5 min).
  - Zombie-sim timeout: if status stays in_progress >40 min, re-authenticate session, re-check once,
      then abandon and resubmit a fresh multi-sim.
  - Batch submission contract via create_multiSim with EXACTLY 8 alpha_expressions ('Rule of 8') and
      visualization=false to accelerate backtests.
  - Pre-flight validation gate: validate_alpha_expressions([...8]) must return 100% pass before
      create_multiSim is allowed.
  - Error introspection loop on 'No alpha ID found in completed simulation': get_SimError_detail ->
      verify operator signatures via get_operators -> fix -> re-run full validation (no blind
      retry).
  - Result retrieval returns {location(URL), alphas:[{alpha_id,sharpe,fitness,turnover,ic}], status,
      errors}.
  - Analysis endpoints available via cnhkmcp: get_alpha_details, get_alpha_pnl, get_alpha_yearly_stats,
      check_correlation.

UNIQUE INNOVATIONS:
  * Economics-first alpha journaling: every round must record a 3-5 step economic hypothesis chain, >=2
      named risk-premium sources (info asymmetry / behavioral bias / market friction), market
      regime, and time horizon — making the log a falsifiable research record rather than a metrics
      dump.
  * final_summary.md.template framed explicitly as a 'tutorial for a reproducer': turning-point table
      (what changed / why / result), success-path one-liner, failure cases with economic lessons,
      and reusable config->mechanism->evidence rules — a distillation discipline most mining repos
      lack.
  * 'Rule of 8' batch constraint + visualization=false speed trick encoded as inviolable skill rules,
      with a neutralization-selection decision table
      (SLOW/FAST/SLOW_AND_FAST/REVERSION_AND_MOMENTUM/CROWDING) keyed to signal turnover regime and
      strategy type.
  * 40-minute zombie-simulation circuit breaker with mandatory re-auth-then-resubmit, plus a no-blind-
      retry recovery loop (get_SimError_detail -> check get_operators signatures -> fix -> full re-
      validate).
  * quality_standards gate on every session: atom_structure (single-dataset), economic_interpretability,
      no_linear_combination, single_mechanism — anti-overfitting design constraints baked into the
      template.
  * ripgrep-based zero-embedding RAG over a BRAIN-specific Resources/ layout with strict per-snippet
      source-path citation and an explicit 'do not copy example alpha code' rule.
  * Typed three-record persistence schema (session_meta/round/final_summary) with merge-not-overwrite
      semantics and yaml.safe_load() parseability as an acceptance criterion.


################################################################################
# quantgpt-track-record
################################################################################
PORT RECOMMENDATION: Do NOT port this as a BRAIN feature module — it contains zero BRAIN/Fast-Expression/API/mining code
      and targets a different platform (QuantGPT A-share LightGBM). Port exactly ONE concept into
      the union toolkit as an optional 'alpha provenance / track-record' utility: a small Python
      helper that (1) canonicalizes an alpha record (expression +
      region/universe/delay/decay/neutralization settings + result metrics) to deterministic JSON,
      (2) SHA-256 hashes it, (3) appends a daily attestations/YYYY-MM-DD.json row {alpha_slug,
      signal_hash, universe, execution_price/delay, model_or_generator_id, attested_at}, and (4)
      optionally makes a (GPG-signed) Git commit so the BRAIN alpha's existence is provably
      timestamped before submission/go-live — defeating look-ahead/retrofit claims. Reuse the new-
      generation schema and the README verification protocol verbatim. Keep it firmly optional and
      out of the core mining path; fix the SHA-256-vs-MD5 inconsistency by standardizing on SHA-256.
      Skip the GPG-key-in-repo and per-day-commit machinery unless verifiable attribution is
      explicitly wanted.

API TECHNIQUES:

UNIQUE INNOVATIONS:
  * Git-as-immutable-timestamp-authority: uses Git commit immutability + commit timestamp (not a DB) as
      the cryptographic clock to PROVE a signal existed before market open — a portable anti-look-
      ahead / anti-retrofit track-record primitive.
  * GPG-signed daily attestation commits with the platform's public key shipped in-repo (fingerprint
      196CC5B1E2DE02EE2BE05C5D3F649E566F7F506C), making the track record forge-resistant and
      attributable to one identity.
  * Externally-reproducible verification protocol (re-hash the platform-served signal, compare to the
      published signal_hash, check the commit timestamp) so a skeptic can audit performance claims
      without trusting the platform.
  * Provenance record binds signal -> exact model artifact version (lgb_YYYYMMDD_HHMMSS) -> universe ->
      execution price (open/close), making each historical signal fully reproducible and its fill
      unambiguous.


################################################################################
# worldquant-miner
################################################################################
PORT RECOMMENDATION: Port into the union skill+toolkit, in priority order: (1) the self-correcting FASTEXPR validator
      stack — fast_expr_ast.py (parser + operator-scope/field-type/event-input checks),
      compiler_knowledge.json (ts_* replacement map + rules), and the
      learn_from_error/learn_from_success persistence — as the local pre-flight gate that conserves
      the 5000/day quota; (2) the BRAIN API layer — simulator_tester.py submit/monitor +
      credential_manager auth + machine_lib's /check (Retry-After), /users/self/alphas harvest
      filters, /data-fields pagination, PATCH alpha props, and the force-neutralization +
      turnover->decay idioms; (3) dedup/correlation gates — template_similarity.py (permutation-
      normalized weighted similarity) and alpha-icu correlation_checker.py (prod-corr histogram ->
      risk verdict); (4) quota/concurrency primitives — simulation_counter.py (EST 5000/day) and
      slot_manager.py (GLB=2 slots); (5) the full backtest_storage.py SQLite schema (esp.
      compiler_knowledge, ast_patterns, field_types event-input cache) as the toolkit's memory; (6)
      operator idioms — machine_lib factories + trade_when event library +
      winsorize(ts_backfill(...),std=4) wrapping + operatorRAW.json (98 ops) as the
      operator/template knowledge base; (7) optionally the Thompson/contextual bandit and BFS/DFS
      strategy as the exploration controller, and the parameter-sweep miner for constant tuning.
      Skip: the GUI, the Next.js/Dify and tradr-platform/polymarket subprojects, the ceremonial
      IR/optimization stage, and the source-file-rewriting model-fleet hack (keep only the downgrade
      concept).

API TECHNIQUES:
  - Auth: POST https://api.worldquantbrain.com/authentication with HTTPBasicAuth(user,pass) on a
      requests.Session; expect 201; reuse session (cookies/auth) thereafter; re-login on 401.
  - Submit sim: POST /simulations json={type:'REGULAR', settings:{instrumentType,region,universe,delay,d
      ecay,neutralization,truncation:0.08,pasteurization:ON,unitHandling:VERIFY,nanHandling:OFF,lang
      uage:FASTEXPR,visualization:false,testPeriod:P5Y0M0D}, regular:<expr>}; 201 -> read Location
      header = progress URL.
  - Poll: GET progress URL; honor 'Retry-After' header for sleep; status field
      COMPLETE/FAILED/ERROR/PENDING/RUNNING; on COMPLETE read data['alpha'] = alpha_id.
  - Fetch alpha: GET /alphas/{id} -> is{sharpe,fitness,turnover,returns,drawdown,margin,longCount,shortC
      ount,pnl,volatility,maxDrawdown,winRate,checks} and correlations{powerPool,prod}.
  - Submission check: GET /alphas/{id}/check honoring Retry-After; parse is.checks DataFrame, read
      PROD_CORRELATION value, FAIL if any check result==FAIL.
  - Set alpha props: PATCH /alphas/{id} json={color,name,tags,regular/combo/selection descriptions}.
  - List/harvest alphas: GET /users/self/alphas?limit=100&offset=N with URL-encoded filters
      status=UNSUBMITTED IS_FAIL, dateCreated ranges, is.sharpe%3E / is.fitness%3E thresholds,
      settings.region, order=-is.sharpe, hidden=false, type!=SUPER.
  - Data fields: GET /data-fields?instrumentType&region&delay&universe&dataset.id&limit=50&offset=N
      (read 'count' first, then paginate); supports &search= ; results in 'results'.
  - Quota/throttle: enforce 5000 sims/day in EST (UTC-5) with warning at 4000; 8 concurrent slots (GLB
      consumes 2); 0.5s spacing between submits; ThreadPoolExecutor(max_workers=8).
  - Resilience: re-auth every ~200 calls in long check loops; treat warning-only alphas as failures;
      force neutralization != NONE.

UNIQUE INNOVATIONS:
  * Self-correcting FASTEXPR AST that LEARNS from simulation errors: classifies BRAIN error messages
      into regex correction rules persisted to ~/.generation_two/fast_expr_patterns.json AND a
      SQLite compiler_knowledge table, and mines successful templates' ASTs into reusable patterns
      fed back into generation prompts.
  * compiler_knowledge.json: an executable rulebook of operator-scope/field-type compatibility plus an
      event-input ts_* replacement map (multiply->ts_multiply, rank->ts_rank, ...) reverse-
      engineered from runtime errors.
  * Permutation-invariant template dedup: normalize_placeholders canonicalizes OPERATOR1/2/3 by left-to-
      right occurrence so reorderings hash identically.
  * Hierarchical contextual Thompson-sampling bandit over region->strategy->persona->operator with
      evolving 'neural personas' (GA over creativity/risk/complexity genes) and a meta-learner that
      picks the best bandit algorithm.
  * BFS/DFS/Hybrid framing of alpha mining (breadth across regions vs depth around a winning template)
      wired into a quota-aware self-sustaining loop.
  * GPU VRAM-aware model-fleet auto-downgrade (deepseek-r1:8b->...->phi3:mini) that detects OOM from log
      strings, auto-pulls smaller models, and rewrites the generator's default model.
  * Exact modeling of BRAIN operational economics: 5000/day EST quota counter, GLB=2-slot accounting,
      warnings-treated-as-red gating, force-risk-neutralization invariant, turnover->decay re-tuning
      table, and Retry-After-honoring /check prod-correlation polling.
  * Multi-stage 'compiler' (Code->Tokens->AST->IR->Expr->optimize) with complexity metrics treating
      FASTEXPR as a real compilation target.


################################################################################
# Brainiac
################################################################################
PORT RECOMMENDATION: Port the paper-to-alpha RAG chain and the BRAIN client wholesale into the union skill/toolkit, but
      fix the gaps. Take: (1) the resumable staged-artifact pipeline pattern (os.path.exists-gated
      checkpoints) as the backbone for any multi-LLM mining flow; (2) the three prompt templates
      verbatim — distill (PDF->strategy JSON w/ taxonomy), dual-grounded FastExpr codegen
      (operators+field-catalog, 'no invented variables'), and neutralization classification — plus
      the bracket/brace JSON-salvage helpers; (3) the data-domain->neutralization `map` heuristic
      table; (4) the region->universe-list combinatorial sweep generator and JSONL done-ledger
      dedup; (5) the WQSession lifecycle (auth + Persona/inquiry challenge, POST /simulations ->
      Location header -> 10s progress poll -> GET /alphas/{id}, login_expired guard) and the
      ~60-column AlphaResult schema + next(...) IS-check flattening as the canonical results-
      tracking layer; (6) the multi-credential sharding (chunk_into_n + one Session per creds file)
      for throughput; (7) both knowledgebase markdowns (syntax.md 113 operators, datasets_*.md
      popularity-annotated catalog) as grounding corpora. Replace its weaknesses with the union
      toolkit's own genetic mining, LOCAL AST/syntax validation before simulation, real
      correlation/dedup math, USA datasets (the missing datasets_usa.md), bounded retry with
      backoff, per-thread DB sessions, and secrets handling. Decide consciously: re-enable the dead
      find_datasets step as a real RAG retrieval (vector search over the catalog) rather than
      dumping the whole table, and generalize the CHN-hardcoded region.

API TECHNIQUES:
  - Auth: POST https://api.worldquantbrain.com/authentication with
      requests.Session.auth=(email,password) basic auth; success iff 'user' in JSON response.
  - Persona/biometric challenge: if 'inquiry' in response, complete at {r.url}/persona?inquiry={inquiry}
      then POST {r.url}/persona with the full response JSON.
  - Submit simulation: POST https://api.worldquantbrain.com/simulations with body {regular:<code>,
      type:'REGULAR', settings:{nanHandling, instrumentType:'EQUITY', delay, universe, truncation,
      unitHandling:'VERIFY', pasteurization, region, language:'FASTEXPR', decay, neutralization,
      visualization:false}}.
  - Async job pattern: read 'Location' response header for the progress URL; poll GET that URL every 10s
      reading r['progress'] (0..1) until r contains key 'alpha' (the alpha id); on non-progress
      response read r['message'] as failure.
  - Fetch results: GET https://api.worldquantbrain.com/alphas/{alpha_id} returns
      id/type/author/settings/regular.code/dateCreated|Submitted|Modified/name/grade/stage/status
      and is{pnl,bookSize,longCount,shortCount,turnover,returns,drawdown,margin,fitness,sharpe,start
      Date,checks[]}.
  - IS checks: r['is']['checks'] is a list of {name,result,limit,value,(ratio),(message)}; extract per-
      check via next((c[field] for c in checks if c['name']==NAME), None). Check names: LOW_SHARPE,
      LOW_FITNESS, LOW_TURNOVER, HIGH_TURNOVER, CONCENTRATED_WEIGHT, LOW_SUB_UNIVERSE_SHARPE, UNITS,
      SELF_CORRELATION, MATCHES_COMPETITION, LOW_RETURNS, LOW_ROBUST_UNIVERSE_SHARPE,
      LOW_ROBUST_UNIVERSE_RETURNS.
  - Platform alpha URL: https://platform.worldquantbrain.com/alpha/{alpha_id}.
  - Rate-limit handling: shard work across multiple credential files (one Session each) to multiply the
      ~3-concurrent-sim-per-account cap; per-session ThreadPoolExecutor(max_workers=10).
  - Resilience: get/post wrapped so any exception recurses/retries indefinitely; login_expired flag set
      when r.json()['detail'] contains 'credentials' to abort in-flight sims.
  - LLM backend: DeepInfra via OpenAI SDK base_url='https://api.deepinfra.com/v1/openai', api_key
      rotation by random.choice over comma-split DEEPINFRA_API_KEYS; LlamaParse via comma-split
      LLAMA_PARSE_API_KEYS rotated by random.choice; response_format={'type':'json_object'}.
  - Internal queue: POST http://localhost:8000/add_alphas (FastAPI) with list[Alpha] JSON; enqueued via
      FastAPI BackgroundTasks.

UNIQUE INNOVATIONS:
  * Filesystem-as-state-machine resumable pipeline: five ordered stages each gated by os.path.exists on
      a checkpoint JSON (.pkl -> .alphas_init.json -> .datasets_from_alphas.json ->
      .code_from_alphas.json -> .alphas.json), giving free crash-resume across an expensive multi-
      LLM chain.
  * Heterogeneous model routing per stage: WizardLM-2-8x22B for strategy distillation (temp 0.3),
      Mixtral-8x22B-Instruct for FastExpr codegen (temp 0.13), Mistral-7B-Instruct-v0.3 for
      neutralization classification (temp 0.2) — cheaper/smaller models for easier classification
      tasks, all via one DeepInfra OpenAI-compatible endpoint.
  * Data-domain -> neutralization-axis prior table (`map` in split_alphas.py): LLM classifies the
      alpha's data type then a hardcoded dict picks which neutralization groupings to sweep —
      encodes a quant intuition that price-volume alphas want market/sector neut, model alphas want
      all four, news wants subindustry, etc.
  * Multi-credential horizontal scaling: shards the alpha list across one WQSession per creds/*.json
      file to bypass BRAIN's 3-concurrent-sim-per-account cap, with each session running its own
      10-worker thread pool.
  * Interactive Persona biometric/inquiry re-auth handling baked into login() — POSTs to {url}/persona
      with the inquiry payload after a human completes the challenge.
  * Dual-grounded codegen prompt that injects BOTH the 113-operator FastExpr reference AND a popularity-
      annotated field catalog (coverage/users/alphas columns) with a hard 'no invented variables'
      constraint.
  * Optional .txt 'main idea' sidecar prepended to parsed PDF text to inject a human steer ('THE MAIN
      IDEA FOR ALPHAS...') ahead of the raw paper.
  * git-pull-as-ingestion: watchdog loop pulls the repo each tick so contributors add research simply by
      committing PDFs/strategies.


################################################################################
# multi-agent-alpha-generation
################################################################################
PORT RECOMMENDATION: Treat this repo as a source of SIMULATION/ENSEMBLE building blocks, not as a BRAIN API client (it
      has none). Port four things into the union toolkit: (1) core/alpha_expression_library.py as a
      local offline FastExpr evaluator/validator to pre-screen LLM-generated alphas (well-formedness
      + non-degenerate output + cheap PnL proxy) before paying for BRAIN simulations — but clearly
      mark its operators as approximations and replace exec(full-builtins) with a sandboxed/AST-
      checked evaluator. (2) analysis/correlation/correlation_analyzer.py's alpha-aware TF-IDF
      tokenizer and multi-axis dedup + diversification score for deduping/ranking a BRAIN alpha pool
      by formula text and returns. (3) batch_interface.py's backend-agnostic LLM layer with OpenAI
      Batch-API submit/poll/cleanup and correct gpt-5/o-series reasoning-model parameter handling,
      as the shared LLM-call utility. (4) The mining-loop mechanics: retry-with-error-context
      generation, deterministic seeded fallback pool, best-of-last-round exemplar injection,
      softmax-by-Sharpe selection, and ticker anonymization — wire these around the real BRAIN
      /simulations API from the brain skill. Optionally include core/core.py's CORE metric and the
      competitive-discussion orchestration as a distinctive (research-grade) multi-agent
      brainstorming module. Do NOT port the SLURM/vLLM config, the matplotlib dashboards, or the
      unsafe exec sandbox verbatim."

API TECHNIQUES:
  - OpenAI Batch API: write JSONL of {custom_id,method:POST,url:/v1/chat/completions,body},
      files.create(purpose='batch'),
      batches.create(endpoint='/v1/chat/completions',completion_window='24h'), poll batches.retrieve
      every 10s up to 300s, on 'completed' read files.content(output_file_id) and parse per-line
      custom_id->choices[0].message.content; on timeout/failed/expired/cancelled fall back to
      synchronous chat.completions; temp-file cleanup in finally.
  - Use OpenAI Batch path only for >5 prompts (cost), direct chat.completions for <=5 (latency).
  - Reasoning models (gpt-5/gpt5/o1/o1-mini/o1-preview/o3/o3-mini) detected by substring match ->
      client.responses.create(input=prompt, reasoning={'effort':GPT5_REASONING_EFFORT},
      text={'verbosity':GPT5_TEXT_VERBOSITY}); use max_completion_tokens not max_tokens; omit
      temperature; read response.output_text.
  - Anthropic: client.messages.create(model,max_tokens=800,temperature=0.1) per prompt (no native
      batch); content[0].text.
  - Auth via env: OPENAI_API_KEY (dotenv load), ANTHROPIC_API_KEY, or explicit api_key arg.
  - Light rate-limiting: 0.1s sleep between sequential discussion turns; alpha-gen max_tokens kept small
      (200) since expressions are short.
  - Local vLLM OpenAI-compatible server at http://host:6102/v1 with /health check,
      generate_batch(messages_batch,max_tokens,temperature).
  - Configurable batch_size (default MAX_PARALLEL_AGENTS=50) chunks prompt dicts before submission.

UNIQUE INNOVATIONS:
  * CORE conversation-quality metric (core/core.py): CORE = Hc_norm * rep_pen^eta * sem_pen^zeta
      combining fitted Zipf exponent (powerlaw), Heaps exponent (log-log vocab-growth polyfit),
      normalized speaker mode-entropy, 3-gram repetition penalty, and semantic-stagnation = 1 - mean
      adjacent-turn cosine similarity (MiniLM embeddings) — an original info-theoretic diagnostic
      for multi-agent dialogue collapse.
  * Competitive/deception discussion mode: prompt explicitly authorizes agents to withhold or mislead
      competitors in a zero-sum capital game, with private 'reasoning' hidden from peers but logged
      — models information-hiding among rival alpha researchers.
  * Alpha-aware TF-IDF tokenizer for expression-similarity dedup
      (correlation_analyzer._alpha_expression_tokenizer): tokenizes FastExpr into function names +
      operators + field names + num_<n> parameter tokens, enabling formula-level cosine similarity
      and operator-usage Jaccard overlap.
  * Softmax capital reallocation across agents (returns/volatility/Sharpe with temperature 'scale' 1-50)
      acting as a tournament-style fittest-alpha selector that conserves total capital.
  * Best-of-last-round alpha exemplar injection: top-3 performing FastExpr strings from the prior month
      are fed back into prompts as few-shot inspiration.
  * Ticker anonymization (Stock A,B,C...) to prevent LLM ticker-memorization bias and lookahead from
      named symbols.
  * Operator-level performance attribution + composite 0-100 diversification score (0.5 returns + 0.3
      expr + 0.2 allocation) and per-month first-try/retry/fallback success-rate accounting.
  * Correct GPT-5/o1/o3 reasoning-model handling (responses.create + reasoning.effort/text.verbosity +
      max_completion_tokens, no temperature) auto-detected by model name, with OpenAI Batch-API
      submit/poll/fallback.


################################################################################
# FinanceMCP-Alpha
################################################################################
PORT RECOMMENDATION: Port only three narrow things; this repo is tangential to BRAIN. (1) The header-injected per-request
      credential pattern (X-Tushare-Token style) and the Streamable-HTTP MCP skeleton from
      src/index.ts — adopt it if the union toolkit ever exposes BRAIN tools over a self-hosted,
      multi-tenant HTTP MCP where each user passes their own BRAIN cookie/token via header rather
      than a shared server secret. (2) The pure-JS WorldQuant operator set + 7 named Alpha101
      formula->implementation pairs (src/utils/operators.ts, src/alphas/index.ts) as a GOLDEN-
      REFERENCE TEST CORPUS for a local FastExpr AST validator — including using its time-axis
      rank() bug and VWAP=(H+L+C)/3 proxy as explicit negative/caveat cases to document the cross-
      sectional-rank pitfall. (3) The MCP tool ergonomics: isError content payloads, enum-
      constrained inputSchema, regex arg validation, and the Markdown report + factor majority-vote
      aggregation as a presentation template. Do NOT port the Tushare data path, the naive
      percentile buy/sell signals, or treat any of this as BRAIN-API knowledge — there is none here.

API TECHNIQUES:
  - Tushare: POST http://api.tushare.pro with JSON body {api_name:'daily', token,
      params:{ts_code,start_date,end_date}, fields:'trade_date,open,high,low,close,vol,amount'};
      error-check via response.data.code!==0 then read response.data.msg.
  - Tushare columnar decode: response.data.data has parallel {fields:[...], items:[[...],...]}; zip
      field names to each row, then parseFloat numeric columns and rename 'vol'->'volume'.
  - MCP credential auth: read X-Tushare-Token request header per call; reject tools/call with -32000 if
      absent; never read token from env. CORS must allowlist X-Tushare-Token, Mcp-Session-Id, Last-
      Event-ID and expose Mcp-Session-Id.
  - Streamable-HTTP MCP: respond to initialize with protocolVersion '2024-11-05' +
      capabilities{tools:{}}; mint Mcp-Session-Id=randomUUID() on initialize and echo via response
      header; return 204 for notifications/*; -32601 for unknown methods; -32000 for missing-session
      non-initialize calls.
  - Session management: in-memory Map keyed by Mcp-Session-Id, bump lastActivity per request,
      setInterval 30-min janitor evicting idle>30min sessions.
  - NO BRAIN API usage at all — no auth/polling/queue/rate-limit against api.worldquantbrain.com; this
      repo never touches BRAIN.

UNIQUE INNOVATIONS:
  * Per-request, header-injected data credential (X-Tushare-Token) so the MCP server is multi-tenant and
      stateless — no shared server-side secret. This is the single most portable idea.
  * Bespoke Streamable-HTTP MCP JSON-RPC transport written directly on Express
      (initialize/tools/list/tools/call/notifications + Mcp-Session-Id session map with 30-min TTL
      sweep) WITHOUT using the @modelcontextprotocol/sdk transport classes.
  * A pure-TypeScript reimplementation of WorldQuant FastExpr operators
      (rank/correlation/covariance/ts_rank/ts_min/ts_max/delta/sma/stddev/sign) and 7 named Alpha101
      formulas, usable as a golden-reference oracle for validating generated alpha expressions —
      including the explicit VWAP=(H+L+C)/3 proxy substitution and a documented (semantically wrong)
      time-axis rank() that doubles as a negative test case.


################################################################################
# WQ-Brain
################################################################################
PORT RECOMMENDATION: Port the API-mechanics, not the architecture. Into the union toolkit's BRAIN client: (1) adopt the
      WQSession Persona/biometric auth branch (inquiry -> /persona link -> POST /persona) — the most
      valuable unique bit; (2) take the simulation runner's Location-header poll + progress logging
      + leftover-retry/re-login drain loop, but replace the recursive monkey-patched get/post with
      bounded exponential backoff + jitter and cap real concurrency at 3; (3) capture the exact
      endpoint catalog and query strings as constants: /authentication, POST /simulations (full
      settings dict shape), GET <Location> (progress/alpha), /alphas/<id>, /alphas/<id>/check,
      /alphas/<id>/correlations/self (corr=record[5], reject>0.7), /alphas/<id>/submit (404=already
      submitted), /users/self/teams, and the server-side-filtered
      /users/self/alphas?stage=IS\\x1fOS&is.sharpe>=...&status=UNSUBMITTED query; (4) port the named
      check constants CONCENTRATED_WEIGHT, LOW_SUB_UNIVERSE_SHARPE, SELF_CORRELATION and the flat
      metric-row schema into the persistence layer (upgrade CSV -> sqlite for dedup). Into the union
      skill/knowledge: fold database.py's categorized FastExpr operator vocabularies and
      commands.py's template generators in as a brute-force candidate-generation fallback, and
      ingest arxiv.txt + from_arxiv() as a vetted 101-Alphas FastExpr seed corpus / translation
      reference. Explicitly do NOT port the recursive-retry transport, the plaintext-creds pattern,
      or the unbounded 10-thread claim. This repo contributes API-detail recall and a seed-alpha
      corpus; it has no genetic/AST/LLM/MCP material to merge.

API TECHNIQUES:
  - Auth: POST https://api.worldquantbrain.com/authentication with HTTP Basic auth via
      requests.Session.auth=(email,password); success => 'user' in JSON.
  - Biometric: if response has 'inquiry', open {url}/persona?inquiry=<inquiry> in browser, then POST
      {url}/persona with the JSON body to complete.
  - Simulate: POST /simulations with {regular: code, type:'REGULAR', settings:{nanHandling,
      instrumentType:'EQUITY', delay, universe, truncation, unitHandling:'VERIFY', pasteurization,
      region, language:'FASTEXPR', decay, neutralization, visualization:False}} -> read
      response.headers['Location'] for the sim progress URL.
  - Poll: GET <Location> every 10s; r['progress'] is 0..1; when r['alpha'] present sim is done;
      r['message'] on failure.
  - Alpha detail: GET /alphas/<alpha_id> -> r['is']['sharpe'|'fitness'|'turnover'|'checks']; checks are
      [{name,result,value}] with results PASS/FAIL/ERROR.
  - Discovery: GET /users/self/teams?status=ACTIVE&members.self.status=ACCEPTED&order=-dateCreated ->
      results[0]['id'] team id.
  - List: GET /users/self/alphas?limit=30&offset=N&stage=IS\x1fOS&is.sharpe>=1.25&is.turnover>=0.01&is.f
      itness>=1&status=UNSUBMITTED&order=-dateCreated&hidden=false -> {results:[...], next:url};
      paginate offset+=limit until next falsy.
  - Re-check: GET /alphas/<id>/check -> ['is']['checks']; poll until response.content non-empty.
  - Correlation: GET /alphas/<id>/correlations/self -> {records:[...]}, correlation = record[5]; also
      SELF_CORRELATION check value; reject if >0.7.
  - Score: GET /teams/<team_id>/alphas/<id>/before-and-after-performance ->
      {'score':{'before','after'}}.
  - Submit: POST /alphas/<id>/submit then poll GET /alphas/<id>/submit; status 404 => already submitted;
      checks include SELF_CORRELATION with result PASS/FAIL.
  - Throttling/limits: only 3 concurrent simulations server-side (uses 10 threads regardless); 10s sim
      poll, 2.5s/5s check-poll backoff; submit one alpha per run for daily limit; gateway-timeout
      responses logged and skipped.
  - Resilience: outer while-loop re-instantiates WQSession on login_expired (detects 'credentials' in
      r.json()['detail']).

UNIQUE INNOVATIONS:
  * Recursive self-patching get/post on the requests.Session subclass for transparent infinite retry
      (novel but unsafe pattern).
  * Explicit Persona/biometric (BVA) auth handling: builds {url}/persona?inquiry=<inquiry> link,
      input()-blocks for manual verification, then POSTs to /persona to resume — most BRAIN clients
      lack this.
  * Server-side pre-filtered alpha discovery query: /users/self/alphas?stage=IS\x1fOS&is.sharpe>=1.25&is
      .turnover>=0.01&is.fitness>=1&status=UNSUBMITTED&hidden=false (the \x1f unit-separator joining
      IS/OS stage values is a non-obvious detail).
  * Use of /teams/<id>/alphas/<id>/before-and-after-performance ('score' before/after) and
      /alphas/<id>/correlations/self (max(record[5]) correlation) endpoints for ranking/dedup.
  * Submission ordering by score 'after' desc and self-correlation asc, with break-after-first-success
      to respect the 1/day submit limit.
  * Named BRAIN IS check identifiers used in code: CONCENTRATED_WEIGHT, LOW_SUB_UNIVERSE_SHARPE,
      SELF_CORRELATION.
  * Side-by-side arxiv.txt (raw Kakushadze 101) vs commands.from_arxiv() (FastExpr-translated) giving an
      operator-translation crosswalk.


################################################################################
# QuantGPT
################################################################################
PORT RECOMMENDATION: Port aggressively from this repo — it is the most BRAIN-operationally-mature variant seen. Into the
      union skill+toolkit take: (1) wq_brain_client.py wholesale as the BRAIN API layer (auth incl.
      biometric-inquiry detection, simulate-poll, the self-correlation-aware submit_alpha state
      machine, delete/PATCH-hidden fallback, concurrent-limit/429 backoff) plus the
      wq_brain_service.py sync service functions (grade gating, grid sweep capped at 36, result
      normalization). (2) expression_parser.py as the local-validation + WQ-lint engine — keep the
      dual-mode design, _WQ_REPLACEMENTS substitution table, _WQ_UNIT_PATTERNS unit-error lint,
      _WQ_REMOTE_ONLY_OPS arity map, and normalize_expression/extract_components for dedup. (3) The
      validation trio anti_overfit.py (4 tests), rolling_validator.py (walk-forward + IC decay), and
      iteration.compute_factor_score (multi-component + external-validator alignment + negative-
      return capping) as the quality-gate suite. (4) The evolutionary controller
      (trajectory_analyzer -> meta_evolution -> mutation_engine/crossover_engine) as the autonomous
      iteration brain, with mutation_engine's diagnose->prompt builder as the centerpiece. (5)
      alpha_tracker.compute_similarity + check_self_correlation as a local pre-submission SC dedup
      gate, backed by the SubmittedAlpha persistence schema. (6) Bake the knowledge-base content (SC
      saturation per operator family, fitness formula Sharpe*sqrt(|Returns|/max(Turnover,0.125)), CN
      D1 A-thresholds, pasteurize/tier-gated operator caveats) directly into the skill's knowledge.
      Generalize the China-only local path and DeepSeek-only cross-review into provider/region-
      agnostic interfaces during the merge; treat the Rust engine and React dashboard as optional,
      non-blocking extras.

API TECHNIQUES:
  - Auth: POST https://api.worldquantbrain.com/authentication with HTTP basic auth (email,password);
      detect {'inquiry':...} => biometric/browser login required; handle 429 with Retry-After
      header.
  - Simulate: POST /simulations body {type:'REGULAR', settings:{instrumentType:'EQUITY', region,
      universe, delay, decay, neutralization, truncation, pasteurization:'ON',
      unitHandling:'VERIFY', nanHandling:'OFF', language:'FASTEXPR', visualization:false},
      regular:<expr>}; read Location header; poll GET <location> every 10s up to 36 attempts
      (~6min); status DONE/COMPLETE -> alpha id from data['alpha'].split('/')[-1]; fall back to GET
      /alphas/{id} for is/oos if missing.
  - Concurrent-limit handling: 429 with detail containing 'CONCURRENT_SIMULATION_LIMIT' -> backoff
      30*(attempt+1)s, _MAX_RETRIES=5; generic 429 -> sleep Retry-After+1.
  - Submit: POST /alphas/{id}/submit; 403 -> parse is.checks for SELF_CORRELATION result/value/limit;
      429 -> backoff 30*(submit_try+1); then poll GET /alphas/{id} up to 12x10s for status ACTIVE or
      SC PASS/FAIL; re-POST submit if SC PASS but still UNSUBMITTED; 3 outer retries.
  - Lifecycle: GET /users/self (user info), GET /users/self/alphas?limit<=100&offset&order=-dateCreated
      (list), DELETE /alphas/{id} with PATCH {hidden:true} fallback on 405, PATCH {hidden:false} to
      unhide.
  - requests.Session with trust_env=False, urllib3 Retry(total=3, backoff_factor=1,
      status_forcelist=[502,503,504]) mounted via HTTPAdapter; connection/timeout errors retried
      with escalating waits.
  - Submit thresholds enforced client-side: sharpe>=1.25, fitness>=1.0, turnover in [0.01,0.7];
      auto_submit only when fitness-derived grade=='A'.
  - Batch grid capped at 36 region x delay x universe x neutralization combos; submit-by-ids capped at
      50, check at 50, finalize at 100, with 5s spacing between submits.
  - QuantGPT Cloud API: POST /api/v1/auth/login {email,password} -> access_token (JWT, ~23h), Bearer
      header, auto re-auth on 401; POST /api/v1/factors (create), POST /api/v1/factors/{id}/values
      batched (30/batch), POST /api/v1/factors/{id}/submit; symbol conversion sh.600519->600519.SH.
  - Local backtest queue API: POST /api/v1/auto_backtest -> 202 {task_id}; poll GET
      /api/v1/tasks/{task_id} until status completed/failed; 429/503 -> backoff 12+12*attempt; GET
      /api/v1/health.

UNIQUE INNOVATIONS:
  * WQ unit-error static linting in the parser (_WQ_UNIT_PATTERNS): regex-detects price+constant
      additions (epsilon) and close/ts_delay(close,N)-1 anti-patterns at parse time in mode='wq',
      preventing common BRAIN dimensional-analysis simulation failures before any API call.
  * Dual-mode parser that is simultaneously a local executable backtest engine AND a WQ-BRAIN
      compatibility checker, with _WQ_REPLACEMENTS giving the exact FastExpr substitute for every
      local-only operator/column (tanh->sign_power(x,0.5), sigmoid->rank(x), ema->decay_linear,
      ts_zscore->(x-ts_mean)/ts_std, turnover_rate->volume/adv20, etc.).
  * Self-correlation-aware submission state machine: parses 403/200 SELF_CORRELATION check from the IS
      checks array, distinguishes ACTIVE / SC_FAIL(value vs limit) / SC_PENDING-TIMEOUT, re-submits
      on the SC-PASS-but-still-UNSUBMITTED race, and treats poll-timeout-with-non-UNSUBMITTED status
      as accepted.
  * Documented 'SC Saturation Rule' knowledge: each operator family (ts_decay_linear, ts_av_diff) +
      rank() template saturates at ~3-5 ACTIVE alphas before self-correlation >0.7 blocks all
      variants, and only a NEW operator family (not window/fundamental/neutralization tweaks)
      unlocks more ACTIVEs — a strategic insight for scaling a BRAIN portfolio.
  * Local pre-submission SC estimate via weighted similarity (0.5 text SequenceMatcher + 0.3 operator
      Jaccard + 0.2 field Jaccard on normalized expressions) to avoid wasting submissions that BRAIN
      would reject for self-correlation.
  * Full XTQuant-QuantaAlpha-derived evolutionary stack wired together: trajectory metrics -> meta-
      evolution EXPLOIT/EXPLORE/RECOMBINE/SIMPLIFY selector -> 8-strategy diagnosis-driven mutation
      + crossover, all emitting ready-to-send LLM prompts.
  * Scoring explicitly aligned to an external independent validator (QuantGPT Cloud): Cloud Alignment is
      25% of the score with a cloud_predicted_pass gate (IC>=0.015, IR>=0.15, turnover<=0.35, >=120
      days) so local grade predicts cloud acceptance.
  * Placebo overfit test combining within-date factor permutation (real IC must beat 95th pct of
      permuted) AND time-shift 5/10/20-day IC decay check — a stronger placebo than either alone.
  * Demand-driven leak-safe fundamental merge: detect fundamental vars in the expression, fetch only
      those quarterly fields, align to daily via pubDate merge_asof (avoiding look-ahead from
      statDate).
  * CN D1 quintile A-rating thresholds documented (Sharpe>=1.625, |Returns|>=6.3%, Fitness>=1.0,
      turnover 1-70%, both sub-universe halves Sharpe>=1.19) and the fitness formula
      Sharpe*sqrt(|Returns|/max(Turnover,0.125)).


################################################################################
# wq_new
################################################################################
PORT RECOMMENDATION: Treat this repo as the reference 'clean BRAIN client + deterministic mining' donor. Into the union
      toolkit port: (1) WorldQuantClient._make_request as the canonical request layer (401 re-auth,
      429 Retry-After float, exponential backoff) plus the exact simulate-poll (202/204/200
      COMPLETE/FAILED) and submit-poll (POST then GET 204->200) loops — these encode real BRAIN
      async semantics; (2) generate_parameter_variations + the validators trio
      (extract_parameters_from_expression, create_expression_variant, validate_alpha_expression) as
      a self-contained, dependency-light parameter-mining + pre-flight-validation module; (3) the
      typed dataclass models with to/from_api_format camelCase mapping and the
      validate_simulation_settings enum tables as the toolkit's schema/reference; (4) the LLM
      normalization helpers (_clean_expression/_extract_expressions) and the category-grouped
      operator-injection prompts as the AI-generation backend (parameterize the LLM provider — it
      currently hardcodes OpenRouter/Gemini); (5) find_successful_alphas +
      validate_alpha_for_submission named-check gate and _calculate_improvements turnover-band
      scorer as the submission/comparison logic. Do NOT rely on it for correlation/dedup, genetic
      mutation, MCP, skills, RAG, persistence/quota tracking, or dashboards — all absent; source
      those from other repos. Use this repo's api/core/models/utils separation as the structural
      template for the merged package.

API TECHNIQUES:
  - Auth: POST https://api.worldquantbrain.com/authentication with
      requests.Session().auth=(username,password); success == HTTP 201; then set Content-Type/Accept
      application/json on the session.
  - Session-expiry: any 401 triggers self.login() (fresh Session + re-auth) and a retry of the same
      request.
  - Rate-limit: on 429 read Retry-After header, float-parse it (fallback to retry_delay), time.sleep,
      retry; handled both in _make_request and inside monitor_simulation.
  - Retries: exponential backoff retry_delay*(2**attempt) (default retry_delay=5, max_retries=3) on
      Timeout/RequestException; default timeout 30s (BRAIN) / 90s (OpenRouter).
  - Simulate: POST /simulations body {type:'REGULAR', settings:{...}, regular:expression} -> 201 +
      Location header = progress URL.
  - Poll: GET progress_url; 202 Accepted=processing, 204=initializing, 200 body status in {COMPLETE,
      FAILED, ERROR, PENDING, RUNNING}; max_attempts=60 @ 5s.
  - Submit alpha: POST /alphas/{id}/submit -> 201, then GET same URL polling (30 @ 10s) where
      204=processing, 200+JSON=final.
  - Data fields: GET /data-fields?instrumentType&region&delay&universe&limit=50[&dataset.id&search];
      paginate via 'count' and offset.
  - Operators: GET /operators (list or {results}).
  - User alphas: GET
      /users/self/alphas?limit&offset&order=-dateCreated&hidden=false[&status=UNSUBMITTED].
  - Alpha details: GET /alphas/{id}; properties PATCH /alphas/{id} sending only non-None
      name/color/tags/description (description nested under regular{}).
  - OpenRouter: POST https://openrouter.ai/api/v1/chat/completions, Authorization: Bearer, plus HTTP-
      Referer and X-Title attribution headers; body {model, messages:[{role:user,content:prompt}],
      temperature[, max_tokens]}; content at choices[0].message.content.

UNIQUE INNOVATIONS:
  * Deterministic parameter-mining (generate_parameter_variations + extract_parameters_from_expression +
      create_expression_variant): position-aware numeric sweep over ±% range, density scaled by
      magnitude (>20 gets 5 values), always keeps the original, cartesian-enumerates, and prunes to
      a cap by removing values furthest-from-original — a non-LLM, non-genetic mining technique with
      reverse-sorted position splicing to avoid offset drift.
  * Closed-loop AI polish with quantified before/after comparison and a turnover-band-aware improvement
      scorer (turnover 'improved' = enters/stays in [0.01,0.7], not monotonic).
  * Full BRAIN async status-code handling encoded as distinct cases: simulation polling treats
      202/204/429(Retry-After float)/200-empty/COMPLETE/FAILED/ERROR separately; submission is POST-
      then-GET-poll where 204=processing, 200=final.
  * Single _make_request() that fuses 401 auto-re-login, 429 Retry-After (float) backoff, and
      exponential-backoff retries with defensive None-response propagation documented as
      intentional.
  * Named-check submission gate listing the exact BRAIN check codes
      (LOW_SHARPE/LOW_FITNESS/LOW_TURNOVER/HIGH_TURNOVER/CONCENTRATED_WEIGHT) that must not FAIL.
  * LLM-as-critic analyze_alpha with a 6-point schema regex-parsed back into structured fields.


---

## Regeneration snippet (Part 2)
```python
import json, textwrap
res=json.load(open('data/repo_extractions.json'))
def w(s,width=100): return "\n".join(textwrap.wrap(s, width, subsequent_indent="      "))
for r in res:
    name=r.get('repo','?').split('/')[-1]
    print(f"\n\n{'#'*80}\n# {name}\n{'#'*80}")
    print("PORT RECOMMENDATION:", w(r.get('portRecommendation','') or ''))
    print("\nAPI TECHNIQUES:")
    for a in (r.get('apiTechniques') or []): print("  -", w(a))
    print("\nUNIQUE INNOVATIONS:")
    for a in (r.get('uniqueInnovations') or []): print("  *", w(a))
```

---

# PART 3 — YOUR LIVE ACCOUNT HISTORY (snapshot 2026-06-17)
- **50 alphas tried**, all USA region. By grade: INFERIOR 40, AVERAGE 7, GOOD 3.
- **3 ACTIVE (submitted)** — and ALL THREE are the same `reversion × volume-surge` family:
  - `Grne00KQ` GOOD sharpe 2.24 fit 1.56 — `rank(-returns) * rank(volume / ts_mean(volume, 120))`
  - `58Lko3MM` sharpe 2.11 fit 1.00 — `rank(-returns / ts_std_dev(returns,20)) * rank(volume / ts_mean(volume,20))`
  - `3qEERo8z` sharpe 1.50 fit 1.01 — reversion × vol-ratio × inverse-vol
- **Strategic read (SC-saturation rule):** the reversion×volume family is nearly tapped out.
  Next ACTIVEs must come from NEW operator families — analyst-revision (`analyst4`/`model17`),
  news/sentiment (`news12`/`sentiment1`), options (`option6/8/9`), cross-sectional value
  (`fundamental6/7`). Full data: `data/my_alpha_history.json`.
