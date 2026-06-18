"""BRAIN MCP server scaffold — expose the toolkit as Claude-callable tools.

The toolkit is already fully usable from the CLI and from Python, so this MCP layer is an
OPTIONAL convenience for driving BRAIN from any MCP client (Claude Desktop, etc.). It maps
the cnhkmcp / Miasyster 15-tool contract onto our verified `BrainClient`.

Tool contract (the capability checklist every BRAIN MCP should satisfy):
  validate_alpha_expressions(exprs[])      -> local AST/lint pass-rate (brain.validator)
  create_multiSim(exprs[<=8], settings)    -> batch simulate (Rule of 8)
  check_multisimulation_status(ids[])      -> poll (>=5 min discipline)
  get_multisimulation_result(ids[])        -> alphas + IS metrics
  get_alpha_details(id)                    -> brain.client GET /alphas/{id}
  get_alpha_pnl(id)                        -> recordsets/pnl
  get_alpha_yearly_stats(id)               -> yearly breakdown
  check_correlation(id)                    -> self_correlation (+prod if Consultant)
  get_SimError_detail(id)                  -> failure introspection (no blind retry)
  get_operators()                          -> the 67 operators
  estimate_self_correlation(expr)          -> LOCAL text-similarity gate (brain.similarity)
  evolve(seeds[])                          -> brain.genetic next generation

To run as a real stdio MCP server, install `mcp` and wire the handlers below to a
`mcp.server.Server`. Kept dependency-free here so importing the package never requires MCP.
"""
from __future__ import annotations

from .client import BrainClient
from .config import SimSettings
from .validator import validate_expression
from .similarity import max_similarity
from . import genetic

TOOLS = [
    "validate_alpha_expressions", "create_multiSim", "check_multisimulation_status",
    "get_multisimulation_result", "get_alpha_details", "get_alpha_pnl",
    "get_alpha_yearly_stats", "check_correlation", "get_SimError_detail",
    "get_operators", "estimate_self_correlation", "evolve",
]


class BrainTools:
    """Plain-Python implementations; an MCP transport just forwards JSON to these."""

    def __init__(self):
        self.client = BrainClient()

    def validate_alpha_expressions(self, exprs: list[str]) -> dict:
        results = {e: validate_expression(e).__dict__ for e in exprs}
        passed = sum(1 for e in exprs if results[e]["ok"])
        return {"pass_rate": passed / max(1, len(exprs)), "results": results}

    def create_multiSim(self, exprs: list[str], settings: dict | None = None) -> list[dict]:
        st = SimSettings(**(settings or {}))
        return [r.__dict__ for r in self.client.batch_simulate(exprs[:8], st)]

    def get_alpha_details(self, alpha_id: str) -> dict:
        return self.client.s.get(f"/alphas/{alpha_id}").json()

    def check_correlation(self, alpha_id: str) -> dict:
        return {"self": self.client.self_correlation(alpha_id),
                "prod": self.client.prod_correlation(alpha_id)}

    def get_operators(self) -> list:
        return self.client.operators()

    def estimate_self_correlation(self, expr: str, catalog: list[str]) -> dict:
        sim, who = max_similarity(expr, catalog)
        return {"max_text_similarity": sim, "closest": who}

    def evolve(self, seeds: list[dict]) -> list[str]:
        return genetic.evolve(seeds)


if __name__ == "__main__":
    print("BRAIN MCP scaffold. Tools:", ", ".join(TOOLS))
    print("Wire BrainTools methods to an `mcp` stdio Server to expose them.")
