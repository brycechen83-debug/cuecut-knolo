#!/usr/bin/env python3
"""Usage: python3 cuecheck.py [INPUT.json|-]

Read UTF-8 JSON from INPUT or stdin. Write one JSON report to stdout.
Intervals are half-open. Findings use zero-based input cue indices.
Exit 0 for a completed check (inspect findings), 2 for rejected input.
Limits: 8 MiB input, 64 digits per integer, 100,000 overlapping pairs.
"""

import json
import math
import re
import sys

MAX_BYTES = 8 * 1024 * 1024
MAX_PAIRS = 100_000
RATE = re.compile(r"([0-9]{1,64})(?:/([0-9]{1,64}))?")


class Rejected(ValueError):
    def __init__(self, rule, reason, **details):
        self.finding = dict(rule=rule, reason=reason, **details)
        super().__init__(reason)


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise Rejected("CLOCK_GUARD", "duplicate_json_key")
        obj[key] = value
    return obj


def integer(token):
    if len(token.lstrip("-")) > 64:
        raise Rejected("CLOCK_GUARD", "integer_too_long")
    return int(token)


def reject_constant(_):
    raise Rejected("CLOCK_GUARD", "invalid_json_constant")


def valid_interval(a, b):
    return type(a) is int and type(b) is int and 0 <= a < b


def valid_string(value):
    return (isinstance(value, str) and bool(value.strip())
            and not re.search(r"[\ud800-\udfff]", value))


def validate(doc):
    if not isinstance(doc, dict) or set(doc) - {"fps", "mode", "in_frame", "out_frame", "cues"}:
        raise Rejected("CLOCK_GUARD", "invalid_document")
    if doc.get("mode") != "CFR":
        raise Rejected("CLOCK_GUARD", "cfr_required")
    fps = doc.get("fps")
    match = RATE.fullmatch(fps) if isinstance(fps, str) else None
    if not match:
        raise Rejected("CLOCK_GUARD", "invalid_fps")
    n, d = int(match[1]), int(match[2] or "1")
    if not 0 < d <= n <= 240 * d:
        raise Rejected("CLOCK_GUARD", "fps_out_of_range")
    if not valid_interval(doc.get("in_frame"), doc.get("out_frame")):
        raise Rejected("CLOCK_GUARD", "invalid_cut")

    if not isinstance(doc.get("cues"), list):
        raise Rejected("CUE_IDENTITY", "array_required")
    seen = set()
    previous = -1
    for i, cue in enumerate(doc["cues"]):
        if not isinstance(cue, dict) or set(cue) != {"id", "text", "start_ms", "end_ms"}:
            raise Rejected("CUE_IDENTITY", "invalid_fields", cue=i)
        if not valid_string(cue["id"]) or cue["id"] in seen:
            raise Rejected("CUE_IDENTITY", "invalid_or_duplicate_id", cue=i)
        if not valid_string(cue["text"]):
            raise Rejected("CUE_IDENTITY", "invalid_text", cue=i)
        if not valid_interval(cue["start_ms"], cue["end_ms"]):
            raise Rejected("CUE_IDENTITY", "invalid_times", cue=i)
        if cue["start_ms"] < previous:
            raise Rejected("CUE_IDENTITY", "unordered_start", cue=i)
        seen.add(cue["id"])
        previous = cue["start_ms"]
    common = math.gcd(n, d)
    return n // common, d // common


def check(doc):
    """Validate first. Return all retained cues and findings, or raise Rejected."""
    n, d = validate(doc)
    scale = 1000 * d
    cut_in, cut_out = doc["in_frame"], doc["out_frame"]

    def sample(ms):
        # First frame whose start is at or after the timestamp.
        return (ms * n + scale - 1) // scale

    findings, kept, active = [], [], []
    pairs = 0
    for i, cue in enumerate(doc["cues"]):
        source = [sample(cue["start_ms"]), sample(cue["end_ms"])]
        if source[0] == source[1]:
            findings.append(dict(rule="FRAME_LOSS", cue=i))
            continue
        left, right = max(source[0], cut_in), min(source[1], cut_out)
        if left >= right:
            findings.append(dict(rule="CUT_BOUNDARY", reason="excluded", cue=i))
            continue
        if [left, right] != source:
            findings.append(dict(rule="CUT_BOUNDARY", reason="clipped", cue=i))

        start, end = left - cut_in, right - cut_in
        # Ordered starts stay ordered after sampling and clipping. Keep nested cues.
        active = [(j, stop) for j, stop in active if stop > start]
        pairs += len(active)
        if pairs > MAX_PAIRS:
            raise Rejected("LAYER_CLASH", "pair_limit_exceeded")
        for j, stop in active:
            findings.append(dict(rule="LAYER_CLASH", cue=i, other=j,
                                 relative_frames=[start, min(stop, end)]))
        active.append((i, end))

        # Each frame lasts >1 ms at supported rates. Flooring then sampling
        # therefore recovers both exact frame boundaries, even after a cut.
        ms = [f * scale // n for f in (start, end)]
        decoded = [sample(t) for t in ms]
        if decoded != [start, end]:
            findings.append(dict(rule="EXPORT_ROUNDTRIP", cue=i))
        kept.append(dict(id=cue["id"], text=cue["text"], source_frames=source,
                         clipped_frames=[left, right], relative_frames=[start, end],
                         start_ms=ms[0], end_ms=ms[1], decoded_frames=decoded))
    return dict(findings=findings, kept=kept)


def main(args):
    if args in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    try:
        if len(args) > 1 or (args and args[0] != "-" and args[0].startswith("-")):
            raise Rejected("CLOCK_GUARD", "invalid_arguments")
        if not args or args[0] == "-":
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        else:
            with open(args[0], "rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise Rejected("CLOCK_GUARD", "input_too_large")
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                         parse_int=integer, parse_constant=reject_constant)
        report = check(doc)
    except Rejected as error:
        report = dict(findings=[error.finding], kept=[])
    except (OSError, ValueError, RecursionError):
        report = dict(findings=[dict(rule="CLOCK_GUARD", reason="unreadable_input")], kept=[])
    else:
        print(json.dumps(report, separators=(",", ":")))
        return 0
    print(json.dumps(report, separators=(",", ":")))
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
