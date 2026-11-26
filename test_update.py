import datetime as dt
import unittest
from unittest.mock import Mock
from update_market_data import annual_rate, make_entry, make_splits, collect


class ProviderTests(unittest.TestCase):
    def test_missing_is_not_zero_or_trailing(self):
        for info in [{'currency': 'JPY'}, {'currency': 'JPY', 'trailingAnnualDividendRate': 100}]:
            with self.assertRaises(ValueError):
                annual_rate(info)

    def test_zero_is_explicit(self):
        self.assertEqual(annual_rate({'currency': 'JPY', 'dividendRate': 0}), 0)

    def test_bad_values(self):
        for value in [True, -1, float('nan'), float('inf'), '100']:
            with self.assertRaises(ValueError):
                annual_rate({'currency': 'JPY', 'dividendRate': value})
        with self.assertRaises(ValueError):
            annual_rate({'currency': 'USD', 'dividendRate': 10})

    def test_metadata_does_not_invent_publication_date(self):
        row = make_entry('9432', dict(currency='JPY', dividendRate=5.3, symbol='9432.T', quoteType='EQUITY'), '2026-11-26')
        self.assertEqual(row['annualDividend'], 5.3)
        self.assertIsNone(row['publishedAt'])
        self.assertEqual(row['fetchedAt'], '2026-11-26')

    def test_reject_wrong_symbol_and_etf(self):
        for symbol, kind in [('8306.T', 'EQUITY'), ('9432.T', 'ETF')]:
            with self.assertRaises(ValueError):
                make_entry('9432', dict(currency='JPY', dividendRate=5, symbol=symbol, quoteType=kind), '2026-11-26')

    def test_split_and_merge_ratios(self):
        series = {dt.datetime(2026, 1, 1): 3, dt.datetime(2026, 7, 1): .5, dt.datetime(2027, 1, 1): 2}
        rows = make_splits('9432', series, '2026-11-26')
        self.assertEqual([r['after'] for r in rows], [3, .5])

    def test_rate_limit_stops_without_erasing_previous(self):
        factory = Mock(side_effect=Exception('HTTP 429'))
        previous = dict(generatedAt='2026-11-20', entries={'9432': {'annualDividend': 5}}, splits=[])
        result, count = collect(['9432', '8306'], previous, factory, '2026-11-26', pause=lambda _: None)
        self.assertEqual(count, 0)
        self.assertEqual(result['entries'], previous['entries'])
        self.assertEqual(result['generatedAt'], '2026-11-20')
        self.assertEqual(factory.call_count, 1)
        self.assertEqual(result['failures']['8306'], 'not requested after rate limit')


if __name__ == '__main__':
    unittest.main()
