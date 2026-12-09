# Using this project in a job search

## Resume bullets (pick 2–3)
- Analysed a **28-day A/B test with 91K users** in Python and SQL. Validated the experiment with sample-ratio-mismatch and power checks, and removed 736 contaminated users before testing.
- Found a **significant +8.5% lift in conversion** (two-proportion z-test, p = 0.004) and showed with **Holm-corrected segment tests and logistic regression** that it came entirely from mobile (+18%).
- Spotted a **novelty effect** and a **3% drop in order value**, and recommended a mobile-only rollout worth an estimated **$260K a year** (bootstrap 95% CI: $68K–$445K), compared with an uncertain $148K for a full launch.
- Wrote a one-page decision memo for non-technical stakeholders that turned the statistical results into a ship decision and next steps.

## How the two projects fit together
| Project 1: E-Commerce Analytics | Project 2: A/B Test |
|---|---|
| Descriptive and diagnostic analysis | Inferential statistics and experimentation |
| SQLite, RFM, cohorts, Excel | DuckDB, hypothesis tests, bootstrap, regression |
| "What happened and who are our customers?" | "Did our change cause this, and should we ship it?" |

## STAR story
- **Situation:** The product team ran a test of a new one-page checkout and wanted to know whether to launch it.
- **Task:** Decide whether to ship, based on trustworthy evidence.
- **Action:** Validated the experiment first (SRM, contamination, power). Tested conversion with a z-test and revenue with a bootstrap. Ran segment tests with Holm correction and checked for a novelty effect.
- **Result:** Recommended shipping on mobile only: about $260K a year, with lower risk than a full launch that could have *lost* money on desktop.

## Questions to prepare for
- *What is SRM and why check it?* Sample ratio mismatch means the group sizes differ from the planned split by more than chance would explain. It usually signals a bug in assignment or logging, and then the results can't be trusted. Here p = 0.47, so it passed.
- *Why a bootstrap for revenue?* Revenue per user is very skewed (most users spend $0). The bootstrap doesn't rely on the normality assumption, and I used a Welch t-test as a cross-check.
- *Why the Holm correction?* Testing 9 segments at α = 0.05 makes a false positive likely (about a 37% chance across 9 tests). Holm controls that and is less conservative than Bonferroni. Without it, "Direct traffic" would have looked like a win.
- *Isn't choosing mobile-only after seeing the data p-hacking?* That's a fair challenge. The mobile result survives multiple-comparison correction, is confirmed by an interaction term in the regression, and has a plausible cause (small screens). To be strict, I'd confirm it with a follow-up test or by monitoring after rollout, which is why it's in the next steps.
- *What is a novelty effect?* Users react to something new at first, and the effect fades over time. That's why the forecast uses weeks 2–4 only.
- *What would you do differently?* Pre-register the segments, use CUPED to reduce variance, and run the test longer to measure repeat-purchase effects.
