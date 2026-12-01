# Acceptor Math Reference: PACE A-Tier e-Process

## 1. Null Hypothesis and Observation Mapping

For **A-tier** (verifiable 0/1 scores), each paired observation `(before, after)` is transformed as:

```
d = after - before  ∈ {-1, 0, +1}
u = 0.5 * (d + 1)  ∈ {0, 0.5, 1}
```

The one-sided improvement test uses the conditional null H₀: E[u_t | F_{t-1}] ≤ 0.5, where F_{t-1} contains prior observations and all information used to choose the next bet. Nonnegative predictable bets make wealth a supermartingale under this composite null. An unconditional average at most 0.5 is insufficient; bounded deterministic task scores alone do not establish the conditional null.

| d | interpretation | u | payoff (u - 0.5) |
|---|---|---|---|
| -1 | regression (pass→fail) | 0 | -0.5 |
| 0  | no change | 0.5 | 0 |
| +1 | improvement (fail→pass) | 1 | +0.5 |

## 2. Betting Martingale (e-Process)

The wealth process is defined as:

```
W_0 = 1
W_t = W_{t-1} * (1 + λ_t * (u_t - 0.5))
```

where `λ_t ∈ [0, 2 - 1e-6]` is the betting fraction chosen adaptively before seeing `u_t`. With this sign restriction, a negative payoff cannot increase wealth.

**Anytime-valid guarantee (Ville's inequality):** For any nonnegative supermartingale W_t with W_0=1,

```
P(∃ t: W_t ≥ 1/α) ≤ α
```

This controls repeated looks within that one valid process under its conditional null. It does not cover repeatedly starting fresh tests on new proposals. Current `decide()` calls reconstruct wealth from their supplied pairs; the loop has no run-wide alpha allocation or persistent statistical wealth account. Accordingly, the implementation does not establish run-wide family-wise error at most α.

## 3. Threshold and Decision

```
threshold = 1/α
path_max = max(W_1, ..., W_n)

A-tier statistical decision, subject to all applicable hard gates:
  path_max ≥ 1/α  →  ACCEPT
  path_max  < 1/α  →  REJECT
```

The code retains the field name `evalue` for compatibility, but `_ons_betting_wealth` and `_wealth_betting` return a path maximum. Ville controls its threshold-crossing event when the underlying process is valid. The maximum is not automatically an e-value with expectation at most one, and must not be multiplied or averaged with other such maxima as if it were.

A process may cross the boundary and later fall below it; recording the crossing is valid under the same process assumptions. Resetting wealth for another proposal is a new test, outside this guarantee. B/C preprocessing and anchor clustering also require their own validity arguments; counting distinct clusters does not prove conditional independence.

## 4. No-Regression Hard Gate (Priority Override)

Before the e-process is evaluated, a **hard gate** checks for regressions:

```
regression := (before ≥ 1.0) AND (after < 1.0)  [pass → fail]
```

If any paired task shows a regression, the decision is immediately **REJECT** regardless of the e-process result. This protects the measured passing tasks; it does not establish compatibility outside that tested population.

**Order of precedence:**

1. Check no-regression hard gate → if any regression, REJECT
2. Run e-process → ACCEPT if e-value ≥ 1/α, else REJECT

If every paired difference is zero, the returned REJECT also carries
`force_review=True` and `degrade_reason="unobservable-by-tier-A"`. The loop
routes this to human review because the test signal did not observe the change.

## 5. A-Tier Binary Decision (No CONTINUE)

A-tier does not use CONTINUE to accumulate observations. Its decision label is
ACCEPT or REJECT, with a separate review flag for unobservable changes. The loop
also handles unavailable baselines before this statistical decision.

## 6. Per-Tier Pairing Table

| Tier | Unit of pairing | Score type | Null m | Scaling |
|------|----------------|------------|--------|---------|
| A | per-task `task_passed` ∈ {0, 1} | Binary | 0.5 | none (discrete) |
| B | correctness of each frozen fact | Continuous [0,1] | 0.5 | none; de-correlation downweight + clip to [-1,1] + e-value total clamp |
| C | aggregate subjective rating | Continuous [0,1] | 0.5 | variance-scaled + cap, then `c_tier_weight` |

## 7. C Tier: Variance Scaling and Cap

Scaling applies to the **C tier only**. For C (aggregate subjective judge scores), raw diffs are scaled before betting, in `acceptor._scale_subjective`:

```
d_scaled = clip(d / (σ * evalue_max_step), -1, 1)
```

where `σ` is the population standard deviation of the current round's diffs (`statistics.pstdev`, replaced by 1.0 when it comes out 0) and `evalue_max_step` is a cap parameter, default 4.0 **on this path**. This prevents a single anomalous round from dominating wealth. A round with fewer than two diffs is returned unscaled, since there is no dispersion to estimate from one point. The scaled diffs are then multiplied by `c_tier_weight` (default 0.05) before betting, which is why pure C essentially never clears the threshold on its own.

**A and B do not use this scaling:**

- **A** bets on the raw binary diffs; they are already bounded to {-1, 0, +1}.
- **B** bets on per-anchor marginal gain, which is an objective quantity, so it is deliberately left unscaled (the B branch skips `_scale_subjective` in the code). B applies instead, in order: optional same-source de-correlation downweighting (`_decorrelate_downweight`), an input clip of each diff to [-1, 1], and finally a clamp of the **resulting e-value** to `evalue_max_step`, whose default on that path is `1e6`, i.e. effectively off unless set lower. Same parameter name as the C path, different default and different meaning; see §9.

## 8. confseq → ONS Fallback Strategy

`_wealth_betting(diffs, alpha)` tries confseq first; falls back to ONS-betting:

### confseq path (if available)
```python
from confseq.betting import betting_mart
u = [0.5*(d+1) for d in diffs]
mart = betting_mart(u, m=0.5, alpha=alpha, theta=1.0)  # positive capital only
e_value = max(mart)
```

### ONS-betting fallback (always available, default env)
Adapts the betting fraction λ using Online Newton Step:
```
Initialize: wealth=1, λ=0, A=0 (sum sq grads), b=0 (sum grads)
LAM_MAX = 2 - 1e-6  # tightened upper bound, see below
For each d_t:
    u_t = 0.5*(d_t + 1)
    payoff_t = u_t - 0.5
    lam_safe_t = clip(λ_t, 0, LAM_MAX)
    factor_t = 1 + lam_safe_t * payoff_t   # always > 0; no max(1e-10, ...) needed
    W_t = W_{t-1} * factor_t
    g_t = payoff_t / factor_t              # gradient of log-wealth
    A ← A + g_t²
    b ← b + g_t
    λ_{t+1} = clip(b / (A + 1), 0, LAM_MAX)  # ONS step
path_max = max(W_1, ..., W_n)             # returned as the legacy evalue field
```

ONS chooses nonnegative λ_t from prior observations. Together with bounded payoffs, positive factors and the conditional null in §1, this yields a nonnegative supermartingale for that process; equality in the conditional null gives a martingale. Ville then controls its boundary-crossing probability. The observation model and repeated fresh proposal tests still require separate justification.

### λ Range and Positive Wealth

λ is limited to `[0, 2−δ]`, so a negative payoff can never increase wealth and `factor` stays
positive. The code uses `factor = 1+λ·payoff` directly, with no separate truncation. Allowing λ=2
would give factor=0 at payoff=-0.5; replacing that afterwards with a small positive number would
change the wealth update and its ONS gradient, and the statistical argument would no longer hold.

**The implementation tightens the λ clip and never truncates the factor:**
- `LAM_MAX = 2 − 1e-6 = 1.999999` (code: `_LAM_MAX` in `tools/sie/acceptor.py`)
- Worst case λ = LAM_MAX, payoff = -0.5: factor = 1 - LAM_MAX·0.5
  - Minimum = 0.0000005 = 5×10⁻⁷ > 0, always positive
- Away from the upper bound, the factor's lower bound is larger and the ONS gradient smaller
- The ONS gradient g = payoff/factor is finite for every possible input, so the wealth update is consistent

**Check the premises separately:** a positive factor only guarantees positive wealth. The
supermartingale property also needs nonnegative, predictable bets and the conditional mean
`E[u_t | F_{t-1}] ≤ 0.5`; only then does Ville's inequality apply.

## 9. Params Reference

| Key | Default | Meaning |
|-----|---------|---------|
| `α` / `alpha` | 0.05 | Threshold parameter: 1/α = 20; conditional single-process bound, not a run-wide guarantee |
| `n_min` | 8 | Minimum anchor count for B-tier |
| `continue_count_cap` | 5 | Max CONTINUE rounds before forcing decision (B/C) |
| `evalue_max_step` | 4.0 on the C path, `1e6` on the B path | One key, two call sites. C: the divisor in the variance scaling of §7. B: a clamp on the total e-value returned by one `decide()` call. |
| `c_tier_weight` | 0.05 | Weight applied to scaled C diffs; keeps pure C from clearing the threshold alone |
| `effective_independent_anchor_min` | 12 | Min independent anchors for B/C |
