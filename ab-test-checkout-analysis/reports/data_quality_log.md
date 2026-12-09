# Data Quality Log

Checks run by `src/clean.py` before any statistics.

| Check | Count | Action |
|---|---|---|
| Internal / test accounts | 25 | Users removed |
| Duplicate event rows (client retries) | 1,500 | Rows removed |
| Users exposed to both variants | 736 | Users removed (contaminated) |
| Events logged before assignment | 60 | Rows removed (clock skew) |
| Event variant differs from assigned variant | 0 | Should be 0 after cleaning |

**Final analysis population:** 91,264 users, 137,123 events.
