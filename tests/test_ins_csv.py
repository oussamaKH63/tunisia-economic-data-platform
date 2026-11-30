import tempfile
import unittest
from pathlib import Path

from ingestion.ins_csv import read_ins_csv


class InsCsvReaderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_finds_header_and_renames_blank_first_column(self):
        # Mirrors INS files: quoted, semicolon-separated, metadata rows with a
        # single non-empty cell, and a blank first header cell.
        path = self.tmp / "sample.csv"
        path.write_text(
            '"NoFilter";"";""\n'
            '"Unit : Number";"";""\n'
            '"Source : INS";"";""\n'
            '"";"";""\n'
            '"";"2019";"2020"\n'
            '"Population";"11.5";"11.7"\n'
            '"Taux";"7.1";"7.4"\n',
            encoding="utf-8",
        )

        df = read_ins_csv(path)

        self.assertEqual(df.columns, ["category", "2019", "2020"])
        self.assertEqual(df.height, 2)
        self.assertEqual(df["category"].to_list(), ["Population", "Taux"])

    def test_values_kept_as_strings(self):
        path = self.tmp / "sample.csv"
        path.write_text('"Libellé";"2021"\n"Indicateur";"42"\n', encoding="utf-8")

        df = read_ins_csv(path)

        self.assertEqual(df["2021"].to_list(), ["42"])


if __name__ == "__main__":
    unittest.main()
