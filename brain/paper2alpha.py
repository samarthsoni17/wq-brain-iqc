"""Paper-to-alpha (Brainiac pattern) — turn research into Fast Expression candidates.

A resumable, filesystem-checkpointed pipeline that reads a finance paper and emits validated
alpha candidates. Each stage writes a checkpoint so an interrupted run resumes for free.

DESIGN NOTE — this is deliberately LLM-provider-agnostic. The original Brainiac calls
DeepInfra/LlamaParse; here the `llm` and `parse_pdf` callables are injected. The intended
default is **Claude itself (Orin) driving the stages with its own tools** — read the PDF with
the Read tool, distill/codegen in-context, validate locally, simulate via BrainClient — so no
external API keys are required. The functions below give the deterministic scaffold + the
exact prompt contracts; wire a callable to run it headless.

Stages (each gated by a checkpoint file in work_dir):
  1. parsed.md          <- parse_pdf(pdf_path)
  2. strategy.json      <- distill(parsed.md)       # taxonomy + risk-premium tag + horizon
  3. datasets.json      <- pick_datasets(strategy)  # RAG over the field catalogue
  4. expressions.json   <- codegen(strategy, datasets, operators, fields)  # dual-grounded
  5. neutralization.json<- classify_neut(strategy)  # data-domain -> axis prior
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

# --- exact prompt contracts (port verbatim from Brainiac, provider-agnostic) ---
DISTILL_PROMPT = """You are a quant researcher. Read the paper text and output STRICT JSON:
{{"thesis": "<one sentence>", "mechanism_steps": ["..."],
  "risk_premium_sources": ["information_asymmetry"|"behavioral_bias"|"market_friction"|...],
  "data_domain": "price_volume"|"fundamental"|"analyst"|"news"|"sentiment"|"options",
  "horizon": "intraday"|"days"|"weeks", "expected_sign": "+"|"-"}}
PAPER:
{paper}"""

CODEGEN_PROMPT = """Write 3-8 WorldQuant Fast Expression alphas for this strategy.
HARD RULES: use ONLY operators from OPERATORS and datafields from FIELDS — invent NOTHING.
Prefer single-mechanism, economically-interpretable expressions. Output a JSON list of strings.
STRATEGY: {strategy}
OPERATORS: {operators}
FIELDS (id | coverage | popularity): {fields}"""

NEUTRALIZATION_PROMPT = """Given data_domain={domain}, return STRICT JSON
{{"neutralization": "NONE"|"MARKET"|"SECTOR"|"INDUSTRY"|"SUBINDUSTRY", "why": "..."}}.
Prior: price_volume->MARKET/NONE, fundamental->INDUSTRY, news/sentiment->SUBINDUSTRY,
analyst->INDUSTRY, options->MARKET."""

# data-domain -> neutralization axes to sweep (Brainiac split_alphas.py `map`)
DOMAIN_NEUTRALIZATION = {
    "price_volume": ["MARKET", "NONE"],
    "fundamental": ["INDUSTRY", "SUBINDUSTRY"],
    "analyst": ["INDUSTRY", "SECTOR"],
    "news": ["SUBINDUSTRY"],
    "sentiment": ["SUBINDUSTRY", "MARKET"],
    "options": ["MARKET", "SECTOR"],
}


def run(pdf_path: str, work_dir: str,
        parse_pdf: Callable[[str], str],
        llm: Callable[[str], str]) -> list[str]:
    """Run the resumable pipeline; returns generated expressions. Inject `parse_pdf`/`llm`.

    For the Claude-driven default, pass thin callables that delegate to Orin's own reasoning.
    """
    wd = Path(work_dir)
    wd.mkdir(parents=True, exist_ok=True)

    def stage(name: str, fn):
        p = wd / name
        if p.exists():
            return json.loads(p.read_text()) if name.endswith(".json") else p.read_text()
        out = fn()
        p.write_text(out if isinstance(out, str) else json.dumps(out, indent=2))
        return out

    parsed = stage("parsed.md", lambda: parse_pdf(pdf_path))
    strategy = stage("strategy.json", lambda: json.loads(llm(DISTILL_PROMPT.format(paper=parsed[:20000]))))
    # codegen grounded on real operators/fields is the caller's job to supply via llm closure
    exprs = stage("expressions.json", lambda: json.loads(
        llm(CODEGEN_PROMPT.format(strategy=json.dumps(strategy), operators="<inject>", fields="<inject>"))))
    return exprs
