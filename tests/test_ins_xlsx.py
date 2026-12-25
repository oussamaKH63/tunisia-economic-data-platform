import tempfile
import unittest
from pathlib import Path

import openpyxl
import polars as pl

from ingestion.ins_xlsx import (
    _repair_periods,
    read_gdp_decomposition,
    read_gdp_value_added,
)
from ingestion.pipeline import _workbook_vintage


def _build_workbook(path: Path) -> None:
    wb = openpyxl.Workbook()

    va = wb.active
    va.title = "PIB prix 2015"
    va.append(["PIB et croissance", None, None, None])
    va.append(["Sur la base des volumes chaînés", None, None, None])
    va.append(["PIB en volume (en millions de Dinars)", "T1-2020", "T2-2020", 2020])
    va.append(["Industrie A", 100.0, 110.0, 210.0])
    va.append(["Produit Intérieur Brut ", 20000.0, 21000.0, 41000.0])
    # Growth-rate blocks that must not overwrite the levels block.
    va.append(["Variation en glissement annuel", "T1-2020", "T2-2020", 2020])
    va.append(["Produit Intérieur Brut ", 1.5, 2.5, 3.5])
    va.append(["Variation en glissement trimestriel", "T1-2020", "T2-2020", 2020])
    va.append(["Produit Intérieur Brut ", 0.1, 0.2, 0.3])

    dc = wb.create_sheet("Décomposition du PIB")
    dc.append(["Décomposition du PIB", None, None, None, None, None])
    dc.append(["(en millions de Dinars)", None, None, None, None, None])
    dc.append([
        "Trimestre",
        "Produit Intérieur Brut",
        "Demande Intérieure",
        "Solde Commercial",
        "Exportation de biens et services",
        "Importations de biens et services",
    ])
    dc.append(["2020-01-01 00:00:00", 20000.0, 21000.0, -1000.0, 5000.0, 6000.0])
    dc.append(["2020-04-01 00:00:00", 20500.0, 21500.0, -1000.0, 5100.0, 6100.0])

    wb.save(path)


class GdpPeriodTest(unittest.TestCase):
    def test_mislabelled_quarter_is_repaired_from_position(self):
        # INS labels the 2023-Q3 column 'T3-2022'.
        header = [None, "2022-Q3", "2022-Q4", "2022",
                  "2023-Q1", "2023-Q2", "2022-Q3", "2023-Q4", "2023"]

        self.assertEqual(
            _repair_periods(header),
            [None, "2022-Q3", "2022-Q4", "2022",
             "2023-Q1", "2023-Q2", "2023-Q3", "2023-Q4", "2023"],
        )

    def test_unresolvable_repeats_raise(self):
        for header in (["2022-Q1", "2022-Q1", "2022-Q2"], ["2022", "2022"]):
            with self.subTest(header=header), self.assertRaises(ValueError):
                _repair_periods(header)

    def test_workbooks_sort_by_release_not_name(self):
        names = ["VA_PIB_Croissance_T3_2026.xlsx", "VA_PIB_Croissance_T4_2025.xlsx",
                 "VA PIB Croissance T1_2025.xlsx"]

        ordered = sorted(map(Path, names), key=_workbook_vintage)

        self.assertEqual([p.name for p in ordered], names[::-1])
        with self.assertRaises(ValueError):
            _workbook_vintage(Path("gdp_final.xlsx"))


class GdpXlsxReaderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.workbook = self.tmp / "VA_PIB_test.xlsx"
        _build_workbook(self.workbook)

    def tearDown(self):
        self._tmp.cleanup()

    @staticmethod
    def _pib(df: pl.DataFrame) -> pl.DataFrame:
        return df.filter(pl.col("industry").str.strip_chars() == "Produit Intérieur Brut")

    def test_value_added_keeps_levels_only(self):
        df = read_gdp_value_added(self.workbook)

        pib = self._pib(df)
        annual = pib.filter(~pl.col("is_quarter") & (pl.col("period") == "2020"))
        self.assertEqual(annual["value_mdt"].to_list(), [41000.0])

        q1 = pib.filter(pl.col("period") == "2020-Q1")
        self.assertEqual(q1["value_mdt"].to_list(), [20000.0])

    def test_value_added_periods_and_flags(self):
        df = read_gdp_value_added(self.workbook)

        self.assertEqual(
            set(df["period"].to_list()), {"2020-Q1", "2020-Q2", "2020"}
        )
        q1 = df.filter(pl.col("period") == "2020-Q1")
        self.assertEqual(q1["is_quarter"].to_list(), [True, True])

    def test_decomposition_parses_dates(self):
        df = read_gdp_decomposition(self.workbook)

        self.assertEqual(df.height, 10)  # 2 quarters x 5 components
        self.assertEqual(df["quarter"].dtype, pl.Date)
        self.assertEqual(df["component"].n_unique(), 5)


if __name__ == "__main__":
    unittest.main()
