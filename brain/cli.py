"""Command-line entrypoint for the BRAIN toolkit.

Usage:
    python -m brain.cli auth                          # verify login
    python -m brain.cli datasets                      # list datasets for a region
    python -m brain.cli sim "ts_rank(close, 20)"      # one alpha, full pipeline
    python -m brain.cli mine --dataset pv1 --max 40   # one mining round
    python -m brain.cli survivors                     # show queued candidates
    python -m brain.cli submit <alpha_id> --confirm   # human submission step
"""
from __future__ import annotations

import argparse
import json

from .client import BrainClient
from .config import SimSettings
from .mining import mine, fields_from_dataset
from .store import AlphaStore
from .validator import validate_expression
from .quota import QuotaManager
from .backlog_submitter import BacklogSubmitter
from .ostrack import OSTracker
from . import genetic, seeds, runner as runner_mod


def _client() -> BrainClient:
    return BrainClient()


def cmd_auth(args):
    c = _client()
    me = c.s.get("/users/self").json()
    print(f"OK  {me.get('fullName')}  id={me.get('id')}  email={me.get('email')}")


def cmd_datasets(args):
    c = _client()
    for d in c.datasets(region=args.region, delay=args.delay, universe=args.universe):
        print(f"{d.get('id'):14} fields={str(d.get('fieldCount')):5} {d.get('name')}")


def cmd_sim(args):
    c = _client()
    st = SimSettings(region=args.region, delay=args.delay, universe=args.universe,
                     neutralization=args.neutralization, decay=args.decay)
    res = c.simulate_one(args.expression, st)
    if not res.ok:
        print("ERROR:", res.error)
        return
    passed, reasons = c.evaluate(res)
    print(f"alpha={res.alpha_id} grade={res.grade} PASS={passed}")
    print("metrics:", json.dumps(res.metrics, indent=2))
    if reasons:
        print("failed gates:", reasons)
    print("checks:", json.dumps(res.checks, indent=2))


def cmd_mine(args):
    c = _client()
    store = AlphaStore()
    fields = fields_from_dataset(c, args.dataset, region=args.region,
                                 delay=args.delay, universe=args.universe,
                                 max_fields=args.fields)
    if not fields:
        print(f"No simulatable MATRIX fields found in dataset {args.dataset}")
        return
    print(f"Mining {len(fields)} fields from {args.dataset} ...")
    summary = mine(c, store, fields,
                   settings=SimSettings(region=args.region, delay=args.delay,
                                        universe=args.universe,
                                        neutralization=args.neutralization),
                   max_candidates=args.max, dry_run=args.dry_run)
    print(json.dumps(summary, indent=2))
    store.close()


def cmd_survivors(args):
    store = AlphaStore()
    rows = store.survivors(limit=args.limit)
    if not rows:
        print("No queued survivors yet.")
    for r in rows:
        print(f"[{r['status']:9}] sharpe={r['sharpe']:.2f} fit={r['fitness']:.2f} "
              f"to={r['turnover']:.2%} id={r['alpha_id']}  {r['expression']}")
    store.close()


def cmd_submit(args):
    c = _client()
    store = AlphaStore()
    # always show self-correlation before a human commits
    corr = c.self_correlation(args.alpha_id)
    print("max self-correlation:", corr if corr is not None else "n/a")
    out = c.submit(args.alpha_id, confirm=args.confirm)
    print(json.dumps(out, indent=2))
    store.close()


def cmd_validate(args):
    """Local pre-flight validation — no network, no quota cost."""
    r = validate_expression(args.expression)
    print(f"valid={r.ok}")
    for e in r.errors: print("  ERROR:", e)
    for w in r.warnings: print("  WARN :", w)
    for s in r.suggestions: print("  FIX  :", s)


def cmd_evolve(args):
    """Breed variants of an expression with the genetic engine (offline)."""
    seeds_in = [{"expression": args.expression, "sharpe": 1.5}]
    children = genetic.evolve(seeds_in, operator=args.strategy)
    print(f"{len(children)} variants ({args.strategy or 'auto'}):")
    for ch in children[:args.limit]:
        print("  ", ch)


def cmd_harvest(args):
    """Pull existing good UNSUBMITTED alphas straight from BRAIN with server-side filters."""
    c = _client()
    rows = c.harvest_alphas(sharpe_min=args.sharpe, fitness_min=args.fitness, region=args.region)
    print(f"{len(rows)} alphas (sharpe>={args.sharpe}, fitness>={args.fitness}):")
    for a in rows[:args.limit]:
        iss = a.get("is", {})
        print(f"  {a.get('id')} sharpe={iss.get('sharpe')} fitness={iss.get('fitness')} {a.get('regular',{}).get('code','')[:60] if isinstance(a.get('regular'),dict) else a.get('regular','')}")


def cmd_seeds(args):
    fam = args.family
    for e in seeds.expressions(fam):
        print("  ", e)
    if not fam:
        print("\nfamilies:", ", ".join(seeds.families()))


def cmd_quota(args):
    q = QuotaManager()
    print(f"sims today (EST): {q.used_today()}/{q.remaining()+q.used_today()}  "
          f"remaining={q.remaining()}  submits today={q.submits_today()}  can_submit={q.can_submit()}")


def cmd_enqueue(args):
    """Add an expression to the backlog (agents call this; never simulate inline)."""
    from .similarity import max_similarity
    from .store import AlphaStore
    bl = BacklogSubmitter()
    st = SimSettings(region=args.region, delay=args.delay, universe=args.universe,
                     neutralization=args.neutralization).to_payload()
    # priority = orthogonality: lower local similarity to existing survivors -> higher priority
    store = AlphaStore()
    catalog = [r["expression"] for r in store.survivors(limit=200)]
    sim, _ = max_similarity(args.expression, catalog) if catalog else (0.0, None)
    priority = round(1.0 - sim, 3)
    rid = bl.enqueue(args.expression, st, agent_id=args.agent, hypothesis=args.why,
                     priority=priority)
    print(f"enqueued id={rid} priority={priority} (None=duplicate)" if rid else "duplicate — not enqueued")
    bl.close(); store.close()


def cmd_backlog(args):
    bl = BacklogSubmitter()
    print("backlog:", json.dumps(bl.stats()), f"| pending={bl.pending_count()}")
    if args.agent:
        for r in bl.results_for(args.agent):
            res = r.get("result") or {}
            print(f"  [{r['status']}] id={r['id']} alpha={r.get('alpha_id')} "
                  f"passed={res.get('passed')} {r['expression'][:60]}")
    bl.close()


def cmd_run(args):
    """Drain the backlog at the 3-wide BRAIN cap (pure Python; --once for a /loop tick)."""
    print(json.dumps(runner_mod.drain_once(cap=args.cap, max_rows=args.max_rows), indent=2))


def cmd_plan(args):
    from .plan import Plan
    plan = Plan()
    if args.seed:
        print("seeded:", plan.seed_if_empty())
    print("plan:", json.dumps(plan.summary()), f"| open={plan.open_count()} refill_needed={plan.needs_refill()}")
    print("\nnext directions:")
    for s in plan.next_todo(args.limit):
        print(f"  [{s.priority:.1f}|{s.status}] {s.id:10} {s.dataset:13} {s.family:9} — {s.title}")
    if args.done:
        plan.update(args.done, status="done")
        print(f"marked {args.done} done")


def cmd_improve(args):
    from .improve import improve
    print(json.dumps(improve(_client()), indent=2, default=str))


def cmd_track_os(args):
    """Snapshot out-of-sample performance of submitted/ACTIVE alphas."""
    c = _client()
    ost = OSTracker()
    out = ost.snapshot(c, alpha_ids=args.alpha_ids or None)
    print("snapshotted:", out["snapshotted"])
    print("\nlatest OS (best realized first):")
    for r in ost.latest():
        print(f"  {r['alpha_id']} {r.get('status')}/{r.get('grade')} "
              f"IS_sharpe={r.get('is_sharpe')} realized_OS_sharpe={r.get('realized_os_sharpe')} "
              f"({r.get('os_pnl_days')}d) haircut={r.get('is_os_haircut')} "
              f"selfcorr={r.get('self_corr')} | {str(r.get('expression'))[:50]}")
    ost.close()


def main():
    p = argparse.ArgumentParser(prog="brain")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--region", default="USA")
        sp.add_argument("--delay", type=int, default=1)
        sp.add_argument("--universe", default="TOP3000")
        sp.add_argument("--neutralization", default="SUBINDUSTRY")

    sp = sub.add_parser("auth"); sp.set_defaults(func=cmd_auth)
    sp = sub.add_parser("datasets"); common(sp); sp.set_defaults(func=cmd_datasets)
    sp = sub.add_parser("sim"); common(sp)
    sp.add_argument("expression"); sp.add_argument("--decay", type=int, default=6)
    sp.set_defaults(func=cmd_sim)
    sp = sub.add_parser("mine"); common(sp)
    sp.add_argument("--dataset", required=True); sp.add_argument("--fields", type=int, default=12)
    sp.add_argument("--max", type=int, default=60); sp.add_argument("--dry-run", action="store_true")
    sp.set_defaults(func=cmd_mine)
    sp = sub.add_parser("survivors"); sp.add_argument("--limit", type=int, default=50)
    sp.set_defaults(func=cmd_survivors)
    sp = sub.add_parser("submit"); sp.add_argument("alpha_id")
    sp.add_argument("--confirm", action="store_true"); sp.set_defaults(func=cmd_submit)
    # new union commands
    sp = sub.add_parser("validate"); sp.add_argument("expression"); sp.set_defaults(func=cmd_validate)
    sp = sub.add_parser("evolve"); sp.add_argument("expression")
    sp.add_argument("--strategy", choices=["EXPLOIT","EXPLORE","RECOMBINE","SIMPLIFY"], default=None)
    sp.add_argument("--limit", type=int, default=20); sp.set_defaults(func=cmd_evolve)
    sp = sub.add_parser("harvest"); sp.add_argument("--sharpe", type=float, default=1.25)
    sp.add_argument("--fitness", type=float, default=1.0); sp.add_argument("--region", default=None)
    sp.add_argument("--limit", type=int, default=30); sp.set_defaults(func=cmd_harvest)
    sp = sub.add_parser("seeds"); sp.add_argument("--family", default=None); sp.set_defaults(func=cmd_seeds)
    sp = sub.add_parser("quota"); sp.set_defaults(func=cmd_quota)
    # backlog-scheduler harness
    sp = sub.add_parser("enqueue"); common(sp); sp.add_argument("expression")
    sp.add_argument("--agent", default="manual"); sp.add_argument("--why", default="")
    sp.set_defaults(func=cmd_enqueue)
    sp = sub.add_parser("backlog"); sp.add_argument("--agent", default=None); sp.set_defaults(func=cmd_backlog)
    sp = sub.add_parser("run"); sp.add_argument("--cap", type=int, default=3)
    sp.add_argument("--once", action="store_true", help="(default) single drain pass")
    sp.add_argument("--max-rows", type=int, default=None); sp.set_defaults(func=cmd_run)
    sp = sub.add_parser("track-os"); sp.add_argument("alpha_ids", nargs="*"); sp.set_defaults(func=cmd_track_os)
    sp = sub.add_parser("plan"); sp.add_argument("--seed", action="store_true")
    sp.add_argument("--limit", type=int, default=8); sp.add_argument("--done", default=None)
    sp.set_defaults(func=cmd_plan)
    sp = sub.add_parser("improve"); sp.set_defaults(func=cmd_improve)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
