# WorldQuant BRAIN Master Alpha Triage


# Sam personal notes
- We seek to produce high-quality predictive signals (Alphas) through our proprietary research platform so as to employ financial strategies focused on exploiting market inefficiencies.

## [CODEX] Historical Triage
Last updated: 2026-05-16

Continuation / operational handover:

```text
WorldQuant/HANDOVER-2026-06-17.md
```

This note consolidates the alphas tried so far, what each one means, what
changed between variants, and what to test next. The main lesson so far:
short-term reversal with a volume/liquidity filter is strong, but now has
correlation pressure because we have already submitted alphas from that family.

## Current Submitted / Likely Submitted

### Submitted yesterday

Expression:

```text
rank(-ts_delta(close, 10)) + rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

Hypothesis:
10-day price reversal plus a medium/long-term volume trend component. This is
broader and lower turnover than a raw 1-day reversal.

Status:
Submitted yesterday. This now creates self-correlation pressure for many
reversal + volume alphas.

### Submitted today: C

Expression:

```text
rank(-returns / ts_std_dev(returns, 20)) * rank(volume / ts_mean(volume, 20))
```

Hypothesis:
1-day volatility-adjusted reversal, scaled up when current volume is high
relative to its 20-day average.

Reported status:
Submitted. Turnover about 63.17%. Self-correlation about 0.66, so it passed
correlation. The platform label was "Needs Improvement", but submission passed.

Triage:
Good daily quota candidate, but it burns most of the raw
`-returns * volume shock` family for today because close variants now correlate
too highly.

### Recommended today: E2

Expression:

```text
rank(-returns) * rank(volume / ts_mean(volume, 120))
```

Settings used:
Decay 12, Truncation 0.05, Neutralization Subindustry, Delay 1, Test Period 1
year.

Hypothesis:
1-day reversal conditioned on volume being high versus a much longer 120-day
baseline. Compared with C, the return leg is less transformed, but the volume
leg is much slower and more structurally different.

Reported checks:
- 8 PASS
- Sharpe 2.24
- Fitness 1.56
- Turnover 28.79%
- Sub-universe Sharpe 1.64
- Self-correlation 0.6784
- Platform quality label: Good

Triage:
Best of the E tuning family. It is preferable to E1 because it passes actual
correlation below 0.7 rather than relying on the "Sharpe better by 10%" escape.
This was recommended for immediate submission.

Suggested metadata:
- Name: Volume Baseline Reversal 120
- Category: Price Volume
- Description: This alpha captures short-term price reversal when today's
  trading volume is elevated relative to its long-term 120-day average. The
  signal goes long recent underperformers and short recent outperformers, with
  stronger conviction when current volume indicates meaningful market
  participation. Subindustry neutralization is used to reduce sector-level bias.

## Family 1: Medium-Horizon Reversal + Volume Trend

This was the first successful cluster. It uses multi-day price reversal and a
medium/long volume ratio. It is less jumpy than raw `-returns`.

### Alpha 1

Expression:

```text
rank(-ts_delta(close, 5)) * rank(ts_mean(volume, 20) / ts_mean(volume, 60))
```

Meaning:
Buy 5-day losers and short 5-day winners, especially when 20-day volume is high
relative to 60-day volume.

Reported aggregate:
- Needs Improvement
- Sharpe 1.80
- Turnover 28.15%
- Fitness 1.11
- Returns 10.79%
- Drawdown 6.57%
- Margin 7.66 bps

Triage:
Aggregate looked decent, but did not become the submitted alpha. Likely weaker
on test/sub-universe/correlation than the later 10-day/120-day variants.

### Try 1: volatility-normalized Alpha 1

Expression:

```text
rank((-ts_delta(close, 5)) / ts_std_dev(returns, 20)) * rank(ts_mean(volume, 20) / ts_mean(volume, 60))
```

Meaning:
Same 5-day reversal idea, but normalized by recent return volatility.

Reported aggregate:
- Needs Improvement
- Sharpe 1.65
- Turnover 27.84%
- Fitness 0.97
- Returns 9.61%
- Drawdown 9.04%
- Margin 6.90 bps

Triage:
Rejected. Vol normalization reduced Fitness and worsened drawdown.

### Try 2: 10-day reversal + 20/120 volume

Expression:

```text
rank(-ts_delta(close, 10)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

Meaning:
Buy 10-day losers and short 10-day winners, with a slower volume trend filter.

Reported aggregate:
- Needs Improvement initially
- Sharpe about 1.70
- Turnover about 20.08%
- Fitness about 1.24
- Returns about 10.62%
- Drawdown about 6.42%
- Margin about 10.58 bps

Later test/check view showed:
- Current row Sharpe 1.50
- Returns 8.98%
- Turnover 19.67%
- Fitness 1.01
- Margin 9.13 bps
- 7 PASS and self-correlation pending at that point

Triage:
Good concept. The final submitted alpha yesterday used a plus/combo variant,
not this exact product expression.

### Submitted plus variant

Expression:

```text
rank(-ts_delta(close, 10)) + rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

Meaning:
An additive blend of 10-day reversal and medium/long volume trend. Addition
makes the alpha less interaction-heavy than the product version.

Status:
Submitted yesterday.

Triage:
This is now the main self-correlation anchor. Avoid close variants today unless
they are clearly different and pass the self-correlation check.

### A smoother 20-day variant proposed

Expression:

```text
rank(-ts_delta(close, 20)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

Status:
Proposed, no reported result.

Triage:
Still same family as yesterday. Only worth testing if we need a lower-turnover
variant and have spare simulations.

## Family 2: VWAP / Intraday Dislocation Reversal

These try to move away from close-to-close reversal by using the gap between
close, VWAP, open, high, and low. This should help reduce correlation with
submitted close-return alphas.

### Alpha 3

Expression:

```text
rank(vwap - close) * rank(ts_mean(volume, 10) / ts_mean(volume, 60))
```

Meaning:
Buy stocks closing below VWAP and short stocks closing above VWAP, conditioned
on short/medium volume strength.

Reported aggregate:
- Needs Improvement
- Sharpe 1.62
- Turnover 43.25%
- Fitness 0.69
- Returns 7.93%
- Drawdown 6.03%
- Margin 3.67 bps

Triage:
Rejected in raw form. Good hypothesis, but Fitness/Margin were too weak.

### Try 3: volatility-normalized VWAP gap

Expression:

```text
rank((vwap - close) / ts_std_dev(returns, 20)) * rank(ts_mean(volume, 20) / ts_mean(volume, 60))
```

Reported aggregate:
- Needs Improvement
- Sharpe 1.36
- Turnover 40.76%
- Fitness 0.54
- Returns 6.35%
- Drawdown 7.65%
- Margin 3.12 bps

Triage:
Rejected. Vol normalization did not help this family.

### A: raw VWAP/close gap with volume spike

Expression:

```text
rank(-(close - vwap) / close) * rank(volume / ts_mean(volume, 20))
```

Equivalent intuition:
`rank((vwap - close) / close) * volume shock`.

Reported checks:
- 6 PASS
- Sharpe 2.04
- Turnover 63.17%
- Sub-universe Sharpe 1.50
- 1 FAIL: Fitness 0.90 below cutoff 1
- Self-correlation was pending when reported

Triage:
Near miss. Good Sharpe, but turnover/margin made Fitness too low.

### B: intraday candle reversal

Expression:

```text
rank((open - close) / (high - low)) * rank(volume / ts_mean(volume, 20))
```

Meaning:
Buy stocks that closed weak relative to the open/range, short stocks that
closed strong, scaled by same-day volume shock.

Reported checks:
- 6 PASS
- Sharpe 2.12
- Turnover 62.39%
- Sub-universe Sharpe 1.80
- 1 FAIL: Fitness 0.98 below cutoff 1
- Self-correlation pending when reported

Triage:
Very close. The hypothesis is promising, but the raw version has slightly too
much turnover or too little margin.

Next surgical variants:

```text
rank(ts_mean((open - close) / (high - low), 3)) * rank(volume / ts_mean(volume, 60))
```

```text
rank(ts_mean((open - close) / (high - low), 5)) * rank(ts_mean(volume, 5) / ts_mean(volume, 60))
```

```text
rank(ts_mean((open - close) / close, 5)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

## Family 3: Raw Short-Term Reversal + Volume Shock

This is the strongest discovered edge, but it is now correlation-constrained.
It buys 1-day losers and shorts 1-day winners, with higher conviction when
volume is unusually high.

### Base raw short-term reversal

Expression:

```text
rank(-returns) * rank(volume / ts_mean(volume, 20))
```

Reported checks:
- 7 PASS
- Sharpe 2.03
- Fitness 1.01
- Turnover 63.06%
- Sub-universe Sharpe 1.68
- 1 FAIL: Self-correlation 0.734 above cutoff 0.7 and Sharpe not better by
  10% or more

Triage:
Strong but failed correlation against the prior submitted pool. It became the
parent of C/E/F tuning.

### C: volatility-normalized raw reversal

Expression:

```text
rank(-returns / ts_std_dev(returns, 20)) * rank(volume / ts_mean(volume, 20))
```

Reported status:
- Submitted
- Turnover 63.17%
- Self-correlation 0.66

Triage:
Submission succeeded because the volatility transform decorrelated it enough.
Now C makes E/F-style variants harder to submit.

### E: slower volume baseline

Expression:

```text
rank(-returns) * rank(volume / ts_mean(volume, 60))
```

Initial reported checks:
- 7 PASS
- Sharpe 2.15
- Fitness 1.12
- Turnover 59.37%
- Sub-universe Sharpe 1.89
- Later self-correlation was reported as very high, around 90%, likely due to C

Triage:
Strong edge, but too correlated in default settings.

### E tuned: Decay 12, Truncation 0.05

Expression:

```text
rank(-returns) * rank(volume / ts_mean(volume, 60))
```

Reported checks:
- 7 PASS
- Sharpe 2.13
- Fitness 1.52
- Turnover 30.52%
- Sub-universe Sharpe 1.86
- 1 FAIL: Self-correlation 0.7724 above cutoff 0.7 and Sharpe not better by
  10% or more

Triage:
Major improvement from smoothing and lower truncation. Worth one more tuning
round, which produced E1/E2/E3.

### E1: same E, heavier smoothing

Expression:

```text
rank(-returns) * rank(volume / ts_mean(volume, 60))
```

Settings:
Decay 16, Truncation 0.03.

Reported checks:
- 8 PASS
- Sharpe 2.08
- Fitness 1.58
- Turnover 25.61%
- Sub-universe Sharpe 1.81
- Self-correlation 0.803, but passed because Sharpe was better by 10% or more
- Platform label: Good

Triage:
Passes, but less clean than E2 because correlation is still high. Use only if
we need another alpha and it remains allowed after E2.

### E2: long volume baseline

Expression:

```text
rank(-returns) * rank(volume / ts_mean(volume, 120))
```

Settings:
Decay 12, Truncation 0.05.

Reported checks:
- 8 PASS
- Sharpe 2.24
- Fitness 1.56
- Turnover 28.79%
- Sub-universe Sharpe 1.64
- Self-correlation 0.6784
- Platform label: Good

Triage:
Best clean pass in this cluster. Recommended for submission.

### E3: short/long smoothed volume ratio

Expression:

```text
rank(-returns) * rank(ts_mean(volume, 5) / ts_mean(volume, 120))
```

Settings:
Decay 12, Truncation 0.05.

Reported checks:
- 8 PASS
- Sharpe 2.12
- Fitness 1.49
- Turnover 23.18%
- Sub-universe Sharpe 1.57
- Self-correlation 0.6928
- Platform label: Average

Triage:
Clean pass, lower turnover than E2, but lower Sharpe/Fitness and weaker label.
Good backup if it is still not too correlated after E2 submission.

### F: smoothed return leg

Expression:

```text
rank(-ts_mean(returns, 3)) * rank(volume / ts_mean(volume, 20))
```

Reported checks:
- 7 PASS
- Sharpe 1.83
- Fitness 1.01
- Turnover 51.80%
- Sub-universe Sharpe 1.50
- Later self-correlation reported around 86%

Triage:
Rejected for today. It is too close to C/E despite lower turnover.

### D: volume acceleration

Expression:

```text
rank(-returns) * rank(ts_delta(volume, 5) / ts_mean(volume, 20))
```

Reported checks:
- 5 PASS
- Sharpe 1.57
- Turnover 71.59%
- Sub-universe Sharpe 1.33
- 2 FAIL: Fitness 0.65 below cutoff 1, turnover 71.59% above cutoff 70%

Triage:
Rejected. Same broad family, worse turnover and Fitness.

### G: intraday return plus volume acceleration

Expression:

```text
rank((open - close) / close) * rank(ts_delta(volume, 5) / ts_mean(volume, 20))
```

Reported checks:
- 5 PASS
- Sharpe 1.68
- Turnover 71.21%
- Sub-universe Sharpe 1.47
- 2 FAIL: Fitness 0.70 below cutoff 1, turnover 71.21% above cutoff 70%

Triage:
Rejected. The volume acceleration leg seems too jumpy.

## Family 4: Low Volatility / Defensive Filters

These tried to reduce risk or normalize signals by volatility. Mixed results:
volatility normalization helped C pass self-correlation, but standalone low-vol
or inverse-vol filters were poor in earlier tests.

### Try 5: 5-day reversal times inverse volatility

Expression:

```text
rank(-ts_delta(close, 5)) * rank(1 / ts_std_dev(returns, 20))
```

Reported aggregate:
- Needs Improvement
- Sharpe 0.68
- Turnover 29.24%
- Fitness 0.35
- Returns 7.86%
- Drawdown 25.30%
- Bad 2020: Sharpe -1.36, Returns -14.90%

Triage:
Reject. Inverse volatility as a direct multiplier behaved badly.

### Low-vol defensive proposed

Expression:

```text
rank(-ts_std_dev(returns, 20)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

Status:
Proposed, no reported result yet.

Triage:
Different from C/E. Worth testing if we need a low-correlation alpha, but do not
expect as much Sharpe as the reversal-volume family.

## Family 5: Volume Structure Without Raw Return

These are intended to be less correlated with the submitted reversal alphas by
removing or reducing the raw return leg.

### Try 4: 5-day reversal times volume rank

Expression:

```text
rank(-ts_delta(close, 5)) * rank(ts_rank(volume, 20))
```

Reported aggregate:
- Needs Improvement
- Sharpe 1.39
- Turnover 48.11%
- Fitness 0.65
- Returns 10.45%
- Drawdown 8.48%
- Margin 4.34 bps

Triage:
Rejected. The volume-rank transform was not enough to produce Fitness.

### Volume contraction + low vol proposed

Expression:

```text
rank(-ts_delta(volume, 20) / ts_mean(volume, 120)) * rank(-ts_std_dev(returns, 20))
```

Status:
Proposed, no reported result.

Triage:
Very different hypothesis. Good candidate for self-correlation diversification,
but may have lower Sharpe.

## Family 6: Trend / Momentum Rather Than Reversal

These deliberately move away from the reversal family to reduce self-correlation
with C/E2.

### Medium-term momentum proposed

Expression:

```text
rank(ts_mean(returns, 20)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

Status:
Currently running or proposed; no reported result yet.

Triage:
High priority for diversification. It is an opposite economic hypothesis from
C/E2.

### Trend minus short-term noise proposed

Expression:

```text
rank(ts_delta(close, 60) - ts_delta(close, 10))
```

Status:
Proposed, no reported result.

Triage:
Very simple and likely low turnover. Worth trying if momentum family does not
fail Sharpe/Fitness.

## Family 7: Additional Proposed Non-C/E Candidates

These were suggested after C/E started creating correlation pressure. They are
intended to be tested while only three simulations can run at once.

### Range reversal, smoothed

Expression:

```text
rank(ts_mean((open - close) / (high - low), 5)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

Fallback if `high - low` or division gives an issue:

```text
rank(ts_mean((open - close) / close, 5)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

Meaning:
Use intraday candle structure instead of close-to-close return.

Triage:
High priority because it is adjacent to B, which almost passed, but smoothed and
less turnover-heavy.

### VWAP dislocation, smoothed

Expression:

```text
rank(ts_mean((vwap - close) / close, 5)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

Meaning:
Buy stocks closing below VWAP persistently, short stocks closing above VWAP
persistently, using a smoother volume regime filter.

Triage:
High priority. It is less close to C/E2 than raw returns.

### Medium reversal without raw volume shock

Expression:

```text
rank(-ts_delta(close, 20)) * rank(-ts_std_dev(returns, 20))
```

Meaning:
Medium-term reversal among calmer stocks.

Triage:
Medium priority. Could pass correlation, but earlier inverse-vol combinations
were weak, so watch Fitness carefully.

## Current Triage Conclusions

### Strongest known alphas

1. E2: `rank(-returns) * rank(volume / ts_mean(volume, 120))`
   - Best current clean pass: Sharpe 2.24, Fitness 1.56, self-corr 0.6784.

2. C: `rank(-returns / ts_std_dev(returns, 20)) * rank(volume / ts_mean(volume, 20))`
   - Submitted, strong Sharpe, self-corr 0.66, but turnover about 63%.

3. E1:
   - Strong Fitness and low turnover, but high self-corr 0.803. It passed via
     the Sharpe improvement rule rather than actual decorrelation.

4. E3:
   - Clean self-corr pass at 0.6928 and low turnover 23.18%, but lower label
     and lower Sharpe than E2.

5. Submitted plus variant:
   - Lower-turnover medium reversal + volume trend. Now a correlation anchor.

### What not to spend more simulations on today

- Raw `rank(-returns) * rank(volume / ts_mean(volume, 20))`
- F-style `rank(-ts_mean(returns, 3)) * rank(volume / ts_mean(volume, 20))`
- D/G volume acceleration forms with `ts_delta(volume, 5) / ts_mean(volume, 20)`
- Try 5 inverse-vol direct multiplier

Reason:
These are either already burned by C/E2 correlation or have poor Fitness /
excess turnover.

### Best next simulations

Run these after the current three finish:

1. Smooth candle reversal:

```text
rank(ts_mean((open - close) / (high - low), 5)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

2. Smooth VWAP dislocation:

```text
rank(ts_mean((vwap - close) / close, 5)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

3. Momentum diversification:

```text
rank(ts_mean(returns, 20)) * rank(ts_mean(volume, 20) / ts_mean(volume, 120))
```

If one is close but Fitness is just below 1, use Decay 12 or 16 and Truncation
0.05 or 0.03. If self-correlation is the issue, alter the volume horizon first
before altering the return horizon.

### Submission rule of thumb

Submit immediately if:
- 8 PASS
- Self-correlation below 0.7, or passes via Sharpe improvement
- Fitness above 1.1 preferred
- Turnover below 35% preferred, but up to 70% is accepted by checks
- Sub-universe Sharpe comfortably above cutoff

For daily quota:
Multiple alphas can help reach the daily cap, but near-duplicates can be removed
or fail self-correlation. After C and E2, the next submission should come from a
different hypothesis: candle/VWAP/momentum/low-vol, not another raw
`-returns * volume` variant.

---

## [GEMINI] Recent Tactical Triage
This document serves as a persistent record of all algorithmic expressions (alphas) we have generated, tested, and iterated on for the WorldQuant BRAIN platform. 

## 1. Price Mean-Reversion with Volume Confirmation
**Hypothesis:** Stocks that have moved significantly in price over a defined window, confirmed by high relative volume, are prone to mean reversion. Neutralizing by industry removes broader market noise.

*   **Iteration 1.0 (Baseline):**
    *   `Formula:` `-1 * group_neutralize(rank(ts_rank(close, 10)) * rank(ts_rank(volume, 10)), subindustry)`
    *   `Status:` Pivoted before full test due to anticipated high turnover.
*   **Iteration 1.1 (Turnover Reduction):**
    *   `Formula:` `-1 * group_neutralize(rank(ts_rank(close, 20)) * rank(ts_rank(volume, 20)), sector)`
    *   `Changes:` Expanded window from 10 to 20 days; broadened grouping from `subindustry` to `sector`.

## 2. Overnight Gap Fade
**Hypothesis:** Stocks that open significantly higher or lower than their previous close tend to fade the gap during the trading day or following days.

*   **Iteration 2.0 (Baseline):**
    *   `Formula:` `-1 * rank(open - delay(close, 1))`
    *   `Status:` Failed. Syntax error (`delay` is not a valid operator).
*   **Iteration 2.1 (Syntax Fix):**
    *   `Formula:` `-1 * rank(open - ts_delay(close, 1))`
    *   `Result:` Sharpe: 1.30 | Turnover: 82.67% | Fitness: 0.41 | Returns: 8.12%
    *   `Diagnosis:` FAILED. Turnover is intrinsically too high (>70%) because the overnight gap changes every single day, triggering constant portfolio reshuffling.

## 3. Volatility-Adjusted Trend / Reversion
**Hypothesis:** Price momentum (or reversion) is stronger when highly correlated with volume trends over a two-week period.

*   **Iteration 3.0 (Syntax Error):** 
    *   `Formula:` `rank(ts_delta(close, 7)) * rank(ts_correlation(volume, close, 14))`
    *   `Status:` Failed (`ts_correlation` is not valid; must be `ts_corr`).
*   **Iteration 3.1 (Trend Following - The Inversion):**
    *   `Formula:` `rank(ts_delta(close, 7)) * rank(ts_corr(volume, close, 14))`
    *   `Result:` Sharpe: -1.42 | Returns: -9.90%
    *   `Diagnosis:` Perfectly inverted signal. The market favored mean-reversion over trend-following for this specific metric.
*   **Iteration 3.2 (Mean Reversion - Sign Flip):**
    *   `Formula:` `-1 * rank(ts_delta(close, 7)) * rank(ts_corr(volume, close, 14))`
    *   `Result:` Sharpe: +1.42 | Turnover: 30.15% | Fitness: 0.81 | Returns: +9.90%
    *   `Diagnosis:` FAILED. The Sharpe ratio is excellent, but Fitness < 1.0 due to 30% turnover. 
    *   `Fix Applied:` Recommended changing GUI "Decay" setting to 15 to artificially suppress turnover and double the Fitness.

## 4. Smooth Returns Mean Reversion
**Hypothesis:** Fading the 20-day smoothed average returns removes micro-chop and captures stable institutional mean reversion.

*   **Iteration 4.0 (Baseline):**
    *   `Formula:` `-1 * group_neutralize(ts_mean(returns, 20), sector)`
    *   `Result:` Sharpe: 1.14 | Turnover: 18.58% | Fitness: 1.13 | Returns: 18.33%
    *   `Diagnosis:` FAILED. "Weight Concentration > 10%" and Sharpe < 1.25. 
    *   `Why:` Because the inner signal was not wrapped in a `rank()`, outliers dominated the portfolio causing >10% capital allocation to single stocks, which also artificially increased the standard deviation of the PnL (lowering Sharpe below the 1.25 gatekeeper).

## 5. Short-Term Price Drop + Long-Term Volume
**Hypothesis:** Short-term sharp price drops (3 days) are heavily bought if the stock has long-term volume stability.

*   **Iteration 5.0 (Baseline):**
    *   `Formula:` `-1 * rank(ts_delta(close, 3)) * rank(ts_rank(volume, 20))`
    *   `Result:` Sharpe: 1.16 | Turnover: 35.16% | Fitness: 0.57
    *   `Diagnosis:` FAILED. Sharpe < 1.25.
*   **Iteration 5.1 (Fortified/Ranked):**
    *   `Formula:` `group_neutralize(rank(-1 * ts_delta(close, 2)) * rank(volume), subindustry)`
    *   `Changes:` Explicit ranking inside neutralization to fix >10% Weight Concentration limit.

## 6. Fundamental Value Anchor
**Hypothesis:** Buying companies with high operating yield relative to their market cap creates an ultra-low turnover portfolio.

*   **Iteration 6.0 (Baseline):**
    *   `Formula:` `group_neutralize(operating_income / (sharesout * close), sector)`
    *   `Result:` Sharpe: 0.26 | Turnover: 4.63% | Fitness: 0.14 | Drawdown: 35%
    *   `Diagnosis:` FAILED. Turnover is beautifully low, but the Sharpe ratio is abysmal because the "Value Factor" crashed massively in the 2020 tech boom (-19% return in 2020).
*   **Iteration 6.1 (Fortified):**
    *   `Formula:` `group_neutralize(rank(operating_income / (sharesout * close)), subindustry)`
    *   `Changes:` Ranked cross-sectionally to fix weight concentration.

## 7. Volatility-Scaled Reversal (The Ultimate Fortification)
**Hypothesis:** To mathematically guarantee a Sharpe Ratio > 1.25, the alpha must be divided by historical volatility. This forces the algorithm to take tiny positions in erratic stocks and large positions in stable stocks, crushing the standard deviation of the portfolio PnL. Strict `rank()` usage eliminates the >10% Weight Concentration flaw.

*   **Iteration 7.0 (The Silver Bullet):**
    *   `Formula:` `group_neutralize(rank(-1 * ts_mean(returns, 5)) / ts_std_dev(returns, 20), subindustry)`
    *   `Status:` **Pending Submission**

---

# Pipeline: "TO BE DONE"

### Immediate Execution
1.  **Run Iteration 7.0**: This formula mathematically targets the two exact reasons we failed previously (Sharpe < 1.25 and Weight > 10%). 
    *   *Settings:* Decay = 5, Truncation = 0.05.
2.  **Run Iteration 6.1**: Test the fundamentally anchored alpha with the new strict `rank()` constraint.
    *   *Settings:* Decay = 5, Truncation = 0.05.
3.  **Run Fortified Iteration 5.1**: `group_neutralize(rank(-1 * ts_delta(close, 2)) * rank(volume), subindustry)`

### Troubleshooting Playbook
*   **If Weight Concentration is still > 10%:** The grouping is too narrow. Drop the Truncation setting from `0.05` to `0.01` in the GUI. This creates a hard cap on maximum position size.
*   **If Sharpe is still < 1.25:** We need to increase the volatility scaling lookback. Change `/ ts_std_dev(returns, 20)` to `/ ts_std_dev(returns, 60)`.
*   **If Turnover is > 70%:** Increase the GUI Decay slider by +5 until turnover drops into the 15-30% sweet spot to maximize Fitness.

### Future Research (Next Session)
1.  **Deeper Fundamental Merging:** Combine price-reversion with fundamental data to create high-Sharpe, low-turnover hybrids. E.g., `rank(operating_income) * rank(-1 * ts_mean(returns, 5))`.
2.  **Options/Sentiment Data:** Explore alternative datasets available in WorldQuant Brain (like implied volatility or news sentiment buzz) which typically have much lower correlation to standard price/volume alphas.
