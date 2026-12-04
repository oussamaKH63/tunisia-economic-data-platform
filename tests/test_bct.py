import tempfile
import unittest
from datetime import date
from pathlib import Path

from ingestion.bct import read_bct_export

_HTML_MONTHS = """<html><body>
<table><tr><td>
<table><thead>
<tr><td>Date/Indicateurs
<tr><td>31/12/2025</td></tr>
<tr><td>31/12/2026</td></tr>
</thead></table>
</td><td>
<table><tr><td>
<table><thead>
<tr><td><b>Janvier</b></td><td><b>Février</b></td></tr>
</thead><tbody class="bct-mod-content-1">
<tr><td>8,00000</td><td>8,00000</td></tr>
<tr><td>7,00000</td><td></td></tr>
<tr></tr>
</tbody></table>
</td></tr></table>
</td></tr></table>
</body></html>
"""

_HTML_ZERO = _HTML_MONTHS.replace("<td>7,00000</td><td></td>",
                                  "<td>7,00000</td><td>0,00000</td>")

_HTML_SERIES = """<html><body>
<table><tr><td>
<table><thead>
<tr><td>Date/Indicateurs
<tr><td>31/01/2026</td></tr>
<tr><td>28/02/2026</td></tr>
</thead></table>
</td><td>
<table><tr><td>
<table><thead>
<tr><td><b>MASSE MONETAIRE M3</b></td>
    <td><b>AVOIRS EXTERIEURS NETS</b></td></tr>
</thead><tbody class="bct-mod-content-1">
<tr><td>156345</td><td>7453</td></tr>
<tr><td>157000</td><td>7500</td></tr>
<tr></tr>
</tbody></table>
</td></tr></table>
</td></tr></table>
</body></html>
"""


class BctReaderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, name: str, content: str, encoding: str = "utf-8") -> Path:
        path = self.tmp / name
        path.write_text(content, encoding=encoding)
        return path

    def test_month_columns_become_monthly_periods(self):
        path = self._write("bct_policy_rate.html", _HTML_MONTHS)

        df = read_bct_export(path)

        self.assertEqual(df.height, 3)
        self.assertEqual(
            df["period_date"].to_list(),
            [date(2025, 1, 1), date(2025, 2, 1), date(2026, 1, 1)],
        )
        self.assertEqual(df["value"].to_list(), [8.0, 8.0, 7.0])
        self.assertEqual(df["series"].n_unique(), 1)
        self.assertEqual(df["source"].unique().to_list(), ["BCT"])
        self.assertEqual(df["period"].to_list(), ["2025-01", "2025-02", "2026-01"])

    def test_zero_rates_are_treated_as_missing(self):
        path = self._write("bct_policy_rate.html", _HTML_ZERO)

        df = read_bct_export(path)

        self.assertEqual(df.height, 3)
        self.assertNotIn(0.0, df["value"].to_list())

    def test_indicator_columns_are_series(self):
        path = self._write("bct_monetary_aggregates.html", _HTML_SERIES)

        df = read_bct_export(path)

        self.assertEqual(df.height, 4)
        self.assertEqual(
            set(df["series"].to_list()),
            {"MASSE MONETAIRE M3", "AVOIRS EXTERIEURS NETS"},
        )
        self.assertEqual(
            df["period_date"].unique().sort().to_list(),
            [date(2026, 1, 1), date(2026, 2, 1)],
        )
        self.assertEqual(df["unit"].unique().to_list(), ["TND"])
        self.assertEqual(df["scale"].unique().to_list(), ["millions"])

    def test_latin1_export_is_decoded(self):
        path = self._write("bct_policy_rate.html", _HTML_MONTHS, encoding="latin-1")

        df = read_bct_export(path)

        self.assertEqual(df.height, 3)

    def test_unknown_dataset_raises(self):
        path = self._write("unknown.html", _HTML_MONTHS)

        with self.assertRaises(ValueError):
            read_bct_export(path)


if __name__ == "__main__":
    unittest.main()
