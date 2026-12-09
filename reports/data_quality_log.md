# Data Quality Log

Issues found and fixed by `src/clean.py`.

| Table | Issue | Rows affected |
|---|---|---|
| customers | Duplicate customer_id rows removed | 45 |
| customers | City casing / whitespace standardised | 180 |
| customers | Missing age imputed with median | 90 |
| customers | Missing channel set to 'Unknown' | 60 |
| products | Category casing standardised | 15 |
| orders | Exact duplicate orders removed | 120 |
| orders | Dates in DD/MM/YYYY converted to ISO | 298 |
| orders | Orders with missing date dropped | 25 |
| orders | Status casing standardised | 368 |
| order_items | Non-positive quantity rows dropped | 40 |
| order_items | Quantity outliers (>20, likely typos) dropped | 8 |
| order_items | Orphan items (order dropped) removed | 48 |
