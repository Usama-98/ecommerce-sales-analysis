# Decision Memo: One-Page Checkout Test

**To:** Head of E-commerce, Product Manager (Checkout) · **Test dates:** 2 Sep – 29 Sep 2024 · **Users:** 91,264

## Recommendation
**Ship the new one-page checkout on mobile only.** Keep desktop on the current checkout and run a follow-up test there.

## Why
- **The new checkout increases purchases.** Conversion rose from 4.99% to 5.42% (**+8.5%**, p = 0.004). The gap held steady through all four weeks.
- **All of the gain comes from mobile.** Mobile conversion is up **+18%**. Desktop shows **no change** (+0.6%).
- **There is a trade-off.** Orders are **3% smaller** because the new design removes the add-on upsell step. On desktop, that loss isn't offset by more purchases, so desktop revenue per user falls by about 5%.
- **The first week overstated the effect.** Week 1 showed +14% because the design was new to users. The forecast below uses weeks 2–4 only.

## Expected impact (annualised)
| Option | Extra revenue per year | Confidence |
|---|---|---|
| Ship to everyone | ~$148K | Low: the result could be negative (−$120K to +$419K) |
| **Ship to mobile only** | **~$260K** | **High: the 95% range is $68K to $445K** |

## Is the test trustworthy?
Yes. The 50/50 split was honoured (p = 0.47). Test accounts, duplicate events, and the 736 users who saw both versions were removed before the analysis.

## Next steps
1. Roll out to mobile this sprint and monitor conversion for 4–6 weeks.
2. Design a desktop version that keeps the upsell, then A/B test it.
3. Engineering: fix the bug that put 0.8% of users in both groups.
