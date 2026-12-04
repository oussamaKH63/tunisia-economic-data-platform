import unittest
from pathlib import Path

from ingestion.pipeline import _slug
from ingestion.registry import reader_for, sector_of


class RegistryTest(unittest.TestCase):
    def test_reader_for_xml(self):
        rc, kwargs = reader_for(Path("x.xml"))
        self.assertEqual(rc.__name__, "IMFSdmx")
        self.assertEqual(kwargs, {})

    def test_reader_for_csv(self):
        rc, _ = reader_for(Path("x.csv"))
        self.assertEqual(rc.__name__, "INSCsv")

    def test_reader_for_xlsx(self):
        rc, kwargs = reader_for(Path("x.xlsx"))
        self.assertEqual(rc.__name__, "GDPValueAdded")
        self.assertEqual(kwargs["also"].__name__, "GDPDecomposition")

    def test_reader_for_html(self):
        rc, kwargs = reader_for(Path("bct_policy_rate.html"))
        self.assertEqual(rc.__name__, "BCTExport")
        self.assertEqual(kwargs, {})

    def test_reader_for_unsupported(self):
        self.assertEqual(reader_for(Path("x.txt")), (None, None))

    def test_sector_of(self):
        self.assertEqual(sector_of(Path("data/raw/ins/labor/emp.xml")), "labor")

    def test_slug(self):
        self.assertEqual(
            _slug("Total production of meat by type"),
            "total_production_of_meat_by_type",
        )
        self.assertEqual(
            _slug("Indice des prix à la consommation"),
            "indice_des_prix_a_la_consommation",
        )


if __name__ == "__main__":
    unittest.main()
