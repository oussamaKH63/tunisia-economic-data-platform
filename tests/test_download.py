import tempfile
import unittest
from pathlib import Path

from ingestion.download import save_if_valid
from ingestion.imf_sdmx import read_imf_sdmx


def _xml(observations: int) -> bytes:
    obs = "".join(
        f'<Obs TIME_PERIOD="{2000 + i}" OBS_VALUE="{i}"/>' for i in range(observations)
    )
    return f'<D><Series INDICATOR="X">{obs}</Series></D>'.encode()


class SaveIfValidTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dest = Path(self._tmp.name) / "monetary" / "X.xml"

    def tearDown(self):
        self._tmp.cleanup()

    def test_valid_file_is_written(self):
        self.assertEqual(save_if_valid(_xml(20), self.dest, read_imf_sdmx), 20)
        self.assertEqual(save_if_valid(_xml(21), self.dest, read_imf_sdmx), 21)
        self.assertEqual(self.dest.read_bytes(), _xml(21))

    def test_bad_response_keeps_the_current_file(self):
        save_if_valid(_xml(20), self.dest, read_imf_sdmx)

        for bad in (b"<html>Service unavailable</html>", b"not xml", _xml(5)):
            with self.subTest(bad=bad[:20]), self.assertRaises(Exception):
                save_if_valid(bad, self.dest, read_imf_sdmx)
            self.assertEqual(self.dest.read_bytes(), _xml(20))


if __name__ == "__main__":
    unittest.main()
