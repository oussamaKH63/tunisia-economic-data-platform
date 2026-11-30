import tempfile
import unittest
from pathlib import Path

import polars as pl

from ingestion.imf_sdmx import read_imf_sdmx

_XML = """<?xml version="1.0" encoding="UTF-8"?>
<message:StructureSpecificData xmlns:message="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message">
  <message:DataSet>
    <Series DATA_DOMAIN="UEM" REF_AREA="TN" INDICATOR="UNE" FREQ="A" UNIT_MULT="0">
      <Obs TIME_PERIOD="2019" OBS_VALUE="15.3"/>
      <Obs TIME_PERIOD="2020" OBS_VALUE="18.0"/>
    </Series>
  </message:DataSet>
</message:StructureSpecificData>
"""


class ImfSdmxReaderTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_reads_series_and_observations(self):
        path = self.tmp / "uem.xml"
        path.write_text(_XML, encoding="utf-8")

        df = read_imf_sdmx(path)

        self.assertEqual(df.height, 2)
        self.assertLessEqual(
            {"data_domain", "indicator", "freq", "unit_mult",
             "time_period", "time_period_raw", "obs_value"},
            set(df.columns),
        )
        self.assertEqual(df["obs_value"].dtype, pl.Float64)
        self.assertEqual(df["obs_value"].to_list(), [15.3, 18.0])
        self.assertEqual(df["unit_mult"].dtype, pl.Int64)
        self.assertEqual(df["time_period"].to_list(), ["2019", "2020"])

    def test_empty_file_raises(self):
        path = self.tmp / "empty.xml"
        path.write_text(
            '<message:StructureSpecificData xmlns:message="x">'
            "<message:DataSet/></message:StructureSpecificData>",
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            read_imf_sdmx(path)


if __name__ == "__main__":
    unittest.main()
