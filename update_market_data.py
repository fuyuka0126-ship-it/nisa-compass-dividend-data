"""Public, fixed-universe data only. Never accepts a portfolio or credentials."""
import argparse
import datetime as dt
import json
import math
import os
from pathlib import Path
import tempfile
import time

BASE = Path(__file__).resolve().parent
JST = dt.timezone(dt.timedelta(hours=9))


def annual_rate(info):
    if info.get('currency') != 'JPY':
        raise ValueError('JPY data required')
    # Never substitute trailingAnnualDividendRate or sum past payments as a forecast.
    value = info.get('dividendRate')
    if value is None:
        raise ValueError('annual rate unavailable')
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1e12:
        raise ValueError('invalid annual rate')
    return float(value)


def make_entry(code, info, day):
    if info.get('symbol') != code + '.T':
        raise ValueError('symbol mismatch')
    if info.get('quoteType') != 'EQUITY':
        raise ValueError('equities only; ETF distributions need separate validation')
    return dict(annualDividend=annual_rate(info), publishedAt=None,
                shareBasisDate=day, importedAt=day, provider='yahoo', fetchedAt=day,
                source=f'https://finance.yahoo.com/quote/{code}.T/',
                period='Yahoo indicated annual rate; company forecast not verified')


def make_splits(code, series, day):
    result = []
    for index, ratio in series.items():
        date = index.strftime('%Y-%m-%d')
        if date > day:
            continue
        if isinstance(ratio, bool) or not math.isfinite(float(ratio)) or not 0 < float(ratio) <= 1e6:
            raise ValueError('invalid split ratio')
        result.append(dict(id=f'yahoo:{code}:{date}', code=code, date=date,
                           before=1, after=float(ratio),
                           source=f'https://finance.yahoo.com/quote/{code}.T/history/'))
    return result


def collect(codes, previous, ticker_factory, day, pause=time.sleep):
    entries = dict(previous.get('entries', {}))
    events = {(s['code'], s['date']): s for s in previous.get('splits', [])}
    failures = {}
    successes = 0
    for index, code in enumerate(codes):
        try:
            ticker = ticker_factory(code + '.T')
            entry = make_entry(code, ticker.get_info(), day)
            # Rate and split history are one transaction; do not update the rate
            # if the matching split history cannot be read.
            history = ticker.history(period='5y', interval='1d', actions=True,
                                     auto_adjust=False, raise_errors=True, timeout=20)
            if 'Stock Splits' not in history:
                raise ValueError('split history unavailable')
            split_events = make_splits(code, history['Stock Splits'][history['Stock Splits'] != 0], day)
            entries[code] = entry
            for event in split_events:
                events[(code, event['date'])] = event
            successes += 1
        except Exception as error:
            rate_limited = '429' in str(error) or 'RateLimit' in type(error).__name__ or 'Too Many Requests' in str(error)
            failures[code] = 'rate limited' if rate_limited else 'fetch failed or annual rate unavailable'
            if rate_limited:
                for remaining in codes[index + 1:]:
                    failures[remaining] = 'not requested after rate limit'
                break
        if index + 1 < len(codes):
            pause(2)
    return dict(version=1, generatedAt=day if successes else previous.get('generatedAt'),
                entries=entries, splits=sorted(events.values(), key=lambda s: (s['code'], s['date'])),
                failures=failures), successes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=0, help='Smoke test only; fixed universe remains unchanged')
    parser.add_argument('--output', type=Path, default=BASE / 'market_dividends.json')
    args = parser.parse_args()
    codes = json.loads((BASE / 'universe.json').read_text())['codes']
    if args.limit < 0:
        parser.error('limit must be nonnegative')
    if args.limit:
        codes = codes[:args.limit]
    import yfinance as yf
    with tempfile.TemporaryDirectory(prefix='nisa-yfinance-') as cache:
        yf.set_tz_cache_location(cache)
        previous = json.loads(args.output.read_text()) if args.output.exists() else dict(entries={}, splits=[], generatedAt=None)
        day = dt.datetime.now(JST).date().isoformat()
        result, successes = collect(codes, previous, yf.Ticker, day)
    print(json.dumps(dict(requested=len(codes), updated=successes, unavailable=len(result['failures'])), ensure_ascii=False))
    if successes == 0:
        print('No successful updates. Existing file was not replaced.')
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix('.tmp')
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    os.replace(temporary, args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
