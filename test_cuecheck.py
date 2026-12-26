"""Run with python3 -B -m unittest -v test_cuecheck from this directory."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import cuecheck


SCRIPT = Path(__file__).with_name("cuecheck.py")


def cue(start=0, end=1000, label="a"):
    return dict(id=label, start_ms=start, end_ms=end, text="Ferry ⛴")


def timeline(*cues, **options):
    doc = dict(fps="25", mode="CFR", in_frame=0, out_frame=250, cues=list(cues))
    return {**doc, **options}


class FrameTests(unittest.TestCase):
    def test_hour_at_fractional_rate(self):
        doc = timeline(cue(3600000, 3601001), fps="30000/1001", out_frame=200000)
        report = cuecheck.check(doc)
        self.assertEqual(report["findings"], [])
        item, = report["kept"]
        self.assertEqual(item["source_frames"], [107893, 107923])
        self.assertEqual([item["start_ms"], item["end_ms"]], [3600029, 3601030])
        self.assertEqual(item["decoded_frames"], item["source_frames"])
        self.assertEqual(cuecheck.check({**doc, "fps": "60000/2002"}), report)

    def test_frame_at_included_start_and_excluded_end(self):
        doc = timeline(cue(0, 40), cue(40, 80, "b"), cue(80, 120, "c"),
                       in_frame=1, out_frame=2)
        report = cuecheck.check(doc)
        self.assertEqual([(f["cue"], f["reason"]) for f in report["findings"]],
                         [(0, "excluded"), (2, "excluded")])
        item, = report["kept"]
        self.assertEqual((item["id"], item["relative_frames"]), ("b", [0, 1]))

    def test_both_sides_clipped(self):
        report = cuecheck.check(timeline(cue(), in_frame=4, out_frame=7))
        self.assertEqual(report["findings"], [dict(rule="CUT_BOUNDARY", cue=0, reason="clipped")])
        item, = report["kept"]
        self.assertEqual(item["source_frames"], [0, 25])
        self.assertEqual(item["clipped_frames"], [4, 7])
        self.assertEqual(item["relative_frames"], [0, 3])
        self.assertEqual([item["start_ms"], item["end_ms"]], [0, 120])

    def test_loss_is_evaluated_before_cut(self):
        report = cuecheck.check(timeline(cue(1, 40), cue(39, 41, "b"), in_frame=1))
        self.assertEqual(report["findings"], [dict(rule="FRAME_LOSS", cue=0)])
        self.assertEqual(report["kept"][0]["source_frames"], [1, 2])

    def test_nested_overlaps_ties_and_touching(self):
        doc = timeline(cue(0, 400), cue(40, 120, "b"), cue(40, 80, "c"),
                       cue(120, 400, "d"), cue(400, 440, "e"))
        report = cuecheck.check(doc)
        self.assertTrue(all(f["rule"] == "LAYER_CLASH" for f in report["findings"]))
        self.assertEqual([(f["other"], f["cue"], f["relative_frames"])
                          for f in report["findings"]], [
                              (0, 1, [1, 3]), (0, 2, [1, 2]),
                              (1, 2, [1, 2]), (0, 3, [3, 10])])

    def test_clash_only_in_removed_section(self):
        report = cuecheck.check(timeline(cue(0, 80), cue(40, 120, "b"), in_frame=2))
        self.assertEqual([f["reason"] for f in report["findings"]], ["excluded", "clipped"])

    def test_sampling_against_direct_frame_membership(self):
        for n, d in [(1, 1), (240, 1), (24000, 1001), (30000, 1001), (60000, 1001)]:
            for start in range(0, 1200, 17):
                end = start + 82
                doc = timeline(cue(start, end), fps=f"{n}/{d}", in_frame=2, out_frame=301)
                report = cuecheck.check(doc)
                frames = [f - 2 for f in range(2, 301)
                          if start*n <= f*1000*d < end*n]
                self.assertEqual(len(report["kept"]), int(bool(frames)))
                if frames:
                    item, = report["kept"]
                    expected = [frames[0], frames[-1] + 1]
                    self.assertEqual(item["relative_frames"], expected)
                    self.assertEqual(item["decoded_frames"], expected)
                    self.assertEqual([item["start_ms"], item["end_ms"]],
                                     [f*1000*d // n for f in expected])

    def test_empty(self):
        self.assertEqual(cuecheck.check(timeline()), dict(findings=[], kept=[]))


class ValidationTests(unittest.TestCase):
    def rejected(self, doc, rule):
        with self.assertRaises(cuecheck.Rejected) as caught:
            cuecheck.check(doc)
        self.assertEqual(caught.exception.finding["rule"], rule)

    def test_fps(self):
        for fps in ["0", "241", "1/2", "1/0", "-5", "0/1", "29.97", "24.0",
                    " 24", "24 ", "1/2/3", "1e2", "25\n", "٢٥", True, 25, [], None]:
            with self.subTest(fps=fps):
                self.rejected(timeline(fps=fps), "CLOCK_GUARD")

    def test_document_and_cut(self):
        for options in [dict(mode="VFR"), dict(in_frame=-1), dict(in_frame=True),
                        dict(out_frame=True), dict(out_frame=0), dict(in_frame=250),
                        dict(in_frame=2.0), dict(out_frame="2"), dict(unknown=1)]:
            self.rejected(timeline(**options), "CLOCK_GUARD")
        self.rejected([], "CLOCK_GUARD")

    def test_cues(self):
        for overrides in [dict(id=" "), dict(id=0), dict(text=None), dict(text="\t"),
                          dict(start_ms=False), dict(start_ms=0.0), dict(start_ms=-1),
                          dict(end_ms=True), dict(end_ms=0), dict(end_ms=-1),
                          dict(text="\ud800"), dict(extra=1)]:
            self.rejected(timeline({**cue(), **overrides}), "CUE_IDENTITY")
        for doc in [timeline(cue(), cue()), timeline(cue(10), cue(1, 20, "b")),
                    timeline(None), timeline({}), timeline(cues="bad")]:
            self.rejected(doc, "CUE_IDENTITY")

    def test_pair_limit_fails_closed(self):
        with patch.object(cuecheck, "MAX_PAIRS", 1):
            self.rejected(timeline(cue(), cue(label="b"), cue(label="c")), "LAYER_CLASH")


class CommandTests(unittest.TestCase):
    def run_cli(self, *args, data=b""):
        run = subprocess.run([sys.executable, "-B", str(SCRIPT), *args],
                             input=data, capture_output=True, timeout=5)
        self.assertEqual(run.stderr, b"")
        return run.returncode, json.loads(run.stdout)

    def test_bad_inputs_no_echo(self):
        private = "unused-sample-123"
        doc = timeline(cue(), cue())
        doc["cues"][0]["text"] = private
        for data in [json.dumps(doc).encode(), b'{"a":1,"a":2}', b'{"a":NaN}',
                     b'9' * 65, b'\xff', b'{', b'[' * 1200]:
            status, report = self.run_cli("-", data=data)
            self.assertEqual(status, 2)
            self.assertEqual(report["kept"], [])
            self.assertNotIn(private, json.dumps(report))
        status, report = self.run_cli(str(SCRIPT / private))
        self.assertEqual(status, 2)
        self.assertNotIn(private, json.dumps(report))

    def test_stdin_and_file(self):
        path = SCRIPT.with_name("example.json")
        status, report = self.run_cli(str(path))
        self.assertEqual(status, 0)
        self.assertEqual((status, report), self.run_cli(data=path.read_bytes()))
        self.assertEqual([c["id"] for c in report["kept"]], ["b", "d", "e"])
        self.assertEqual(len(report["findings"]), 6)
        self.assertEqual(report["findings"][4]["relative_frames"], [45, 60])


if __name__ == "__main__":
    unittest.main()
