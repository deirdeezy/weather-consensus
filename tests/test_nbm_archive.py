import gzip
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "scripts"))
import nbm_archive as na


def test_saves_once_and_never_keeps_a_bad_file(tmp_path):
    day, calls = date(2026, 12, 24), []

    def good(url):
        calls.append(url)
        return b" CYXT    NBM  NBE GUIDANCE    12/24/2026  1200 UTC\n"
    assert na.save(tmp_path, day, 12, lambda u: None) == "missing"
    assert na.save(tmp_path, day, 12, lambda u: b"<html>error</html>") == "failed"
    assert not list(tmp_path.rglob("*.gz"))
    assert na.save(tmp_path, day, 12, good) == "saved"
    assert na.save(tmp_path, day, 12, good) == "kept"
    assert calls == ["https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.20261224/12/text/blend_nbetx.t12z"]
    assert b"CYXT" in gzip.decompress((tmp_path / "12" / "20261224.txt.gz").read_bytes())
