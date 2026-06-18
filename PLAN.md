# PLAN — strategy backlog (auto-rendered from data/plan.json)

_Updated 2026-06-17T15:17:07.056057+00:00_  ·  open: 8  ·  {'todo': 8}

| pri | status | id | dataset | family | best Sharpe | title |
|----:|--------|----|---------|--------|------------:|-------|
| 1.0 | todo | anl-rev | analyst4 | analyst | — | Analyst estimate-revision momentum |
| 1.0 | todo | anl-disp | model17 | analyst | — | Analyst forecast dispersion / disagreement |
| 1.0 | todo | news-sent | news12 | news | — | News-sentiment decay |
| 1.0 | todo | soc-buzz | socialmedia12 | sentiment | — | Social-media attention/buzz |
| 1.0 | todo | opt-skew | option8 | options | — | Options-implied skew / vol |
| 1.0 | todo | val-yield | fundamental6 | value | — | Fundamental yield (EV/earnings/cashflow) |
| 1.0 | todo | risk-resid | model51 | risk | — | Systematic-risk residual reversal |
| 1.0 | todo | earn-drift | earnings4 | earnings | — | Post-earnings-announcement drift |

## Hypotheses

- **anl-rev** (analyst4, neut=INDUSTRY): Sell-side EPS/target revisions underreact (info diffusion); rising revisions predict drift.
- **anl-disp** (model17, neut=INDUSTRY): High disagreement → overpricing (behavioral); short high-dispersion names.
- **news-sent** (news12, neut=SUBINDUSTRY): News sentiment is impounded with lag; decayed sentiment predicts short-horizon drift.
- **soc-buzz** (socialmedia12, neut=SUBINDUSTRY): Retail attention spikes precede short-term reversal (liquidity provision premium).
- **opt-skew** (option8, neut=MARKET): Implied skew encodes crash fear / informed positioning ahead of spot moves.
- **val-yield** (fundamental6, neut=INDUSTRY): Cheapness vs peers earns a value risk premium; rank within sector.
- **risk-resid** (model51, neut=MARKET): Idiosyncratic returns (beta-neutralised) mean-revert faster than total returns.
- **earn-drift** (earnings4, neut=SUBINDUSTRY): Prices underreact to earnings surprises → drift in the surprise direction.