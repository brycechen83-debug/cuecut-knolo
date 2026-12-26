import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cuecheck import check, Rejected
from srtcut import parse_srt, render

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "example.json").read_text(encoding="utf-8"))


class SrtTests(unittest.TestCase):
    def test_fixture(self):
        cues = parse_srt((ROOT / "harbor.srt").read_bytes())
        for a, b in zip(cues, DATA["cues"], strict=True):
            self.assertEqual({**a, "id": b["id"]}, b)

    def test_multiline_bom_crlf(self):
        raw = "\ufeff2\r\n00:00:00,000 --> 00:00:01,300\r\n海港\r\nPort\r\n"
        c, = parse_srt(raw.encode())
        self.assertEqual(c["text"], "海港\nPort")
        self.assertEqual(c["end_ms"], 1300)

    def test_malformed(self):
        for payload in [b"1\n00:00:60,000 --> 00:01:01,000\nX",
                        b"1\n00:00:00,000 --> 00:00:01,000\nmissing\n2\n-->\nY",
                        b"bad", b"", b"\xff"]:
            with self.assertRaises((ValueError, Rejected)):
                parse_srt(payload)

    def test_serialized_track_samples(self):
        kept = check(DATA)["kept"]
        cues = parse_srt(render(kept))
        doc = {**DATA, "in_frame": 0, "out_frame": 90, "cues": cues}
        replay = check(doc)["kept"]
        self.assertEqual([x["relative_frames"] for x in replay],
                         [[0, 15], [30, 60], [45, 90]])

    def test_cli_keeps_existing_file_and_omits_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "new.srt"
            cmd = [sys.executable, "-B", ROOT / "srtcut.py", ROOT / "harbor.srt",
                   "--cfr", "30000/1001", "--cut", "30", "120", "--write", out]
            p = subprocess.run(cmd, capture_output=True, check=True)
            self.assertNotIn(b"harbor", p.stdout)
            self.assertEqual(json.loads(p.stdout)["kept"], 3)
            self.assertEqual(len(parse_srt(out.read_bytes())), 3)
            out.write_bytes(b"keep")
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
            self.assertEqual(out.read_bytes(), b"keep")
