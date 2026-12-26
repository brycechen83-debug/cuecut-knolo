"""Strict UTF-8 SRT adapter for a single CFR timeline. No uploads or overwrites."""
import argparse
import json
import re
import sys
from pathlib import Path

from cuecheck import MAX_BYTES, Rejected, check

STAMP = r"([0-9]{2,9}):([0-5][0-9]):([0-5][0-9]),([0-9]{3})"
TIMES = re.compile(STAMP + r"[ \t]+-->[ \t]+" + STAMP)


def ms(fields):
    h, m, s, u = map(int, fields)
    return ((h * 60 + m) * 60 + s) * 1000 + u


def timestamp(t):
    seconds, u = divmod(t, 1000)
    minutes, s = divmod(seconds, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02}:{m:02}:{s:02},{u:03}"


def parse_srt(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("input too large")
    text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    text = text.strip("\n")
    if not text.strip() or "\x00" in text:
        raise ValueError("empty or binary subtitle")
    cues = []
    for i, block in enumerate(re.split(r"\n(?:[ \t]*\n)+", text)):
        lines = block.split("\n")
        match = TIMES.fullmatch(lines[1]) if len(lines) >= 3 else None
        if (not match or not re.fullmatch(r"[0-9]+", lines[0])
                or any("-->" in s for s in lines[2:])):
            raise Rejected("CUE_IDENTITY", "unsupported_srt_block", cue=i)
        times = match.groups()
        cues.append(dict(id=lines[0], start_ms=ms(times[:4]), end_ms=ms(times[4:]),
                         text="\n".join(lines[2:])))
    return cues


def render(items):
    return "".join(f"{i}\n{timestamp(c['start_ms'])} --> {timestamp(c['end_ms'])}\n"
                   f"{c['text']}\n\n" for i, c in enumerate(items, 1)).encode("utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--cfr", required=True, help="Confirmed exact CFR, e.g. 30000/1001")
    p.add_argument("--cut", type=int, nargs=2, metavar=("IN", "OUT"), required=True)
    p.add_argument("--write", type=Path, help="Optional new SRT file for review")
    args = p.parse_args()
    try:
        with args.source.open("rb") as f:
            cues = parse_srt(f.read(MAX_BYTES + 1))
        report = check(dict(mode="CFR", fps=args.cfr, in_frame=args.cut[0],
                            out_frame=args.cut[1], cues=cues))
        items = report["kept"]
        if args.write:
            if not items or any(e["rule"] == "EXPORT_ROUNDTRIP" for e in report["findings"]):
                raise ValueError("no exportable subtitle track")
            payload = render(items)
            with args.write.open("xb") as f:
                f.write(payload)
        print(json.dumps(dict(findings=report["findings"], kept=len(items),
                              written=bool(args.write)), indent=2))
        return 0
    except Rejected as exc:
        print(json.dumps(exc.finding), file=sys.stderr)
    except FileExistsError:
        print("Output exists. Choose a new path.", file=sys.stderr)
    except (OSError, ValueError):
        print("Check paths and UTF-8 input. Empty output tracks are not written.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
