# NISA Compass public dividend data

Public market facts only. No portfolio CSVs, quantities, account information, receipt histories, credentials, or personal backups belong in this repository.

The fixed universe comes from NISA Compass's existing public sample stock master and public dividend references. It is independent of any user's imported portfolio. The initial universe is limited; stocks outside it remain unconfirmed. ETFs and REITs are not automatically replaced with equity dividend rates.

`yfinance` retrieves Yahoo's `dividendRate` and past stock splits. The annual rate is **not asserted to be the company's latest forecast**. Missing fields do not become zero; trailing dividends are never substituted. Publication dates and future payment dates are not invented. Retrieval dates are recorded separately. A rate-limit stops the run and preserves existing values.

Run with Python 3.11 and `pip install -r requirements.txt`, then `python update_market_data.py`. Tests: `python -m unittest discover`.

The workflow runs once per weekday, with a 10-minute limit, one job at a time, no artifacts or dependency caches, and only the standard GitHub-hosted runner. It commits only `market_dividends.json`. It uses no paid API, Cloudflare resource, database, R2, or billing change. It needs no stored API key.

Yahoo data usage was previously reviewed by the user for this project. yfinance is an unofficial client; outages, coverage gaps and update delays remain possible. Actual cash receipts still come from the broker's dividend-history CSV.
