# A05 · Funding and collateral monitor

A treasury analyst's historical review queue. Compare secured overnight Treasury repo financing (SOFR) with unsecured federal funds (EFFR), then check whether repo transaction pricing itself was unusually dispersed. This is not a haircut, collateral valuation, forecast, or live alert service.

## Measured result

NY Fed rates matched on 2,143 effective dates, 2018-04-03 through 2026-10-30. The model flagged 25 unique dates: 24 spread alerts, 11 dispersion alerts, overlapping. On 17 September 2019, SOFR minus EFFR was +295 bp against a prior median of +2 bp; both rules flagged. These are review rules with no independently labelled incidents, so the count is not precision or validation. Some calendar effects are routine; the near-month-end tag identifies the last four calendar dates of a month, not a causal explanation.

## Implementation and run

- Join by effective date, not by forward-filling holidays; 12 EFFR-only dates were excluded. The prior 60 matched observations determine the spread baseline. Dispersion uses the prior 60 valid SOFR interquartile widths; two published widths were unavailable and not imputed.
- Spread flags a two-sided deviation from the median. Dispersion flags upward deviations only. Deviation floors are 12 bp and 10 bp respectively; above these floors, each cutoff is five times the prior median absolute deviation scaled by 1.4826. This fixed demonstration policy was not tuned to any objective. Effective dates are not timestamps; an operational alert would wait until both series have been disseminated, monitor revisions, and maintain an as-of ledger.
- From this folder run Python 3.10+ `python run.py`, then `python -m unittest -v`. Use `--cache` with the original API responses named `sofr.json` and `effr.json` for replication. Open `index.html` locally and use `alerts.csv` for review records. Checksummed URLs and results are in `report.json`. No source responses are packaged.

Source: Federal Reserve Bank of New York [Markets Data APIs](https://markets.newyorkfed.org/static/docs/markets-api.html), [reference-rate methodology](https://www.newyorkfed.org/markets/reference-rates/additional-information-about-reference-rates), [terms and disclaimers](https://www.newyorkfed.org/privacy/termsofuse.html). No endorsement.
