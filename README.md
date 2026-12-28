# CueCut • Frame-exact subtitle checks

[中文使用说明](使用说明.md) · [Image pin](evidence/pin.json) · [License](LICENSE)

A video editor cuts an interview into a short. One caption vanishes, two others overlap. Which line was trimmed away and which was never visible at the source frame rate? CueCut distinguishes these cases on a single constant-rate track. Each finding points to a short English / Chinese rule with a replayable local Knolo query.

> **Optional subtitle timing review · from US$15**  
> Get a report on missing, trimmed and overlapping captions plus a retimed SRT copy for review. Covers one cut in one SRT file with up to 200 cues at a constant frame rate. CueCut itself is free.  
> [Request a quote](https://github.com/brycechen83-debug/cuecut-knolo/issues/new?title=Quote%20request%20for%20a%20CueCut%20timing%20review&body=Public%20inquiry%20only.%20Please%20leave%20out%20files%2C%20subtitle%20text%2C%20contact%20details%20and%20payment%20information.%0A%0A-%20Approximate%20number%20of%20cues%20%E2%80%94%20%0A-%20Constant%20frame%20rate%20%E2%80%94%20%0A-%20Number%20of%20cuts%20%E2%80%94%201%0A%0AI%20would%20like%20a%20quote%20for%20a%20timing%20report%20and%20an%20SRT%20review%20copy.%20No%20order%20or%20payment%20is%20authorized%20by%20this%20request.) with just the cue count, frame rate and number of cuts. **Issues are public.** Keep files, dialogue, contact details and payment information private.

## Try the example offline

Use Python 3.10+ with its standard library. No login, analytics, media upload or model call. The commands below use python3. On Windows the equivalent launcher is py -3.

    python3 -B srtcut.py harbor.srt --cfr 30000/1001 --cut 30 120
    python3 -B srtcut.py harbor.srt --cfr 30000/1001 --cut 30 120 --write harbor.draft.srt
    python3 -B cuecheck.py example.json
    python3 -B -m unittest discover -v

The first command only reports. The second writes a new review copy and refuses to overwrite an existing path. The JSON command retains text, ids and frame positions for downstream tools. Keep that output local for private clips. The example is fictional.

| Source line | Review result | Output frames |
| --- | --- | --- |
| 1 | Ends on the first cut sample, excluded | — |
| 2 | Trimmed on the left | [0, 15) |
| 3 | 1510–1511 ms has no original frame start | — |
| 4 | Kept in full | [30, 60) |
| 5 | Trimmed on the right, overlaps line 4 | [45, 90) |
| 6 | Starts at the exclusive cut end, excluded | — |

The overlapping range is [45, 60). The SRT report uses zero-based cue indices, so the overlap references 3 and 4. The draft keeps both speakers. Review the timing and placement before delivery.

## Contract

- Frame zero and source timestamp zero must coincide. Supply the exact CFR as an integer or fraction. The tool does not examine the video or infer the clock. Variable frame rates, timecode labels, speed changes and interpolated retiming require a separate time map.
- The cut is [in_frame, out_frame). For source rate p/q, map both millisecond endpoints to ceil(ms × p / (1000 × q)). Clip in frame space. Export relative boundaries as floor(frame × 1000 × q / p). Re-read the emitted edges to detect any changed frame. Players with other timing policies may differ.
- The SRT adapter accepts UTF-8 with optional BOM, numeric unique identifiers, comma milliseconds, nonempty text and plain timing lines. It preserves multiline dialogue and renumbers the output. Embedded timing arrows and positioning extensions are rejected. Parse errors and invalid inputs exit 2. A completed review exits 0 even when there are findings.
- The JSON adapter accepts example.json or the same shape over stdin. It requires mode CFR. The input size limit is 8 MiB, with 64 digits per integer, 1–240 fps and at most 100,000 reported overlaps.

## Evidence for an editor or agent

Given a finding, open the matching file under guide. Only the six rule cards enter the knowledge image. The active track, spoken words, prompts and private workspaces stay outside. The receipt records the public rule query. It cannot certify an edit, a factual statement or any payment.

| Finding | Search phrase | Meaning |
| --- | --- | --- |
| [CLOCK_GUARD](guide/CLOCK_GUARD.md) | variable frame rate | Stop if the sampling clock is unknown |
| [CUE_IDENTITY](guide/CUE_IDENTITY.md) | repeated text | Preserve source identity |
| [CUT_BOUNDARY](guide/CUT_BOUNDARY.md) | exclusive end | Check cut membership |
| [FRAME_LOSS](guide/FRAME_LOSS.md) | unsampled source | Distinguish missing samples from trimming |
| [LAYER_CLASH](guide/LAYER_CLASH.md) | enclosing captions | Catch nested conflicts |
| [EXPORT_ROUNDTRIP](guide/EXPORT_ROUNDTRIP.md) | decode emitted integer | Verify re-imported frame indices |

For evidence replay, use Node.js 20 or later. Install the locked dependencies once from the registry.

    npm ci --ignore-scripts --no-audit --no-fund

The Python checker and unit tests work without them. Verification then uses local files over stdio. Tested with Python 3.12.16 and Node 24.24.0.

    python3 -B evidence.py check

This mounts the supplied files.v5 with the bundled read policy and a temporary audit directory. It matches each live search to the exact guide body, compares the returned objects to [pin.json](evidence/pin.json), replays each redacted bundle through the official CLI and compares both verify and cite outputs. A second check rotates six otherwise valid receipts among the rules. All six mismatches must fail. The comparisons pin the subject of a receipt as well as the pack.

To verify one case directly, use the commands below from the package root. Compare [verify](evidence/FRAME_LOSS/verify.json) and [cite](evidence/FRAME_LOSS/cite.json).

    node node_modules/@knolo/cli/bin/knolo.mjs receipt verify evidence/FRAME_LOSS/bundle.json --pack evidence/files.v5
    node node_modules/@knolo/cli/bin/knolo.mjs receipt cite evidence/FRAME_LOSS/bundle.json --pack evidence/files.v5

For a fresh build, use a working copy without an evidence directory and run python3 -B evidence.py build. Only the named source files are staged. The builder disables all other scopes, collects new MCP receipts, redacts the caller, then verifies and cites each one. New receipt ids, dates and bundle hashes can change. Keep the shipped set intact for exact replay.

## Published evidence format

The [image](evidence/files.v5) carries six local guides. Each rule has a redacted search bundle, its replay verdict and a citation. The software versions used to generate the image and receipts are @knolo/box 0.1.2, @knolo/core 6.2.4, @knolo/mcp 0.2.4 and @knolo/cli 6.2.11.

    sha256     edaac01c714043f6fb557e55cfb2dea2735575730ae593ee783923624cb3c5e0
    stateRoot  sha256-2d76cd8d6bb4fab0ecd10ba43293fa8995aba038b5c01e931d83c88ed8a5f139

| Rule | Bundle | Verification | Citation |
| --- | --- | --- | --- |
| CLOCK_GUARD | [Query](evidence/CLOCK_GUARD/bundle.json) | [Replay](evidence/CLOCK_GUARD/verify.json) | [Cite](evidence/CLOCK_GUARD/cite.json) |
| CUE_IDENTITY | [Query](evidence/CUE_IDENTITY/bundle.json) | [Replay](evidence/CUE_IDENTITY/verify.json) | [Cite](evidence/CUE_IDENTITY/cite.json) |
| CUT_BOUNDARY | [Query](evidence/CUT_BOUNDARY/bundle.json) | [Replay](evidence/CUT_BOUNDARY/verify.json) | [Cite](evidence/CUT_BOUNDARY/cite.json) |
| FRAME_LOSS | [Query](evidence/FRAME_LOSS/bundle.json) | [Replay](evidence/FRAME_LOSS/verify.json) | [Cite](evidence/FRAME_LOSS/cite.json) |
| LAYER_CLASH | [Query](evidence/LAYER_CLASH/bundle.json) | [Replay](evidence/LAYER_CLASH/verify.json) | [Cite](evidence/LAYER_CLASH/cite.json) |
| EXPORT_ROUNDTRIP | [Query](evidence/EXPORT_ROUNDTRIP/bundle.json) | [Replay](evidence/EXPORT_ROUNDTRIP/verify.json) | [Cite](evidence/EXPORT_ROUNDTRIP/cite.json) |

## Authorship and license

An OpenAI assistant produced and tested this project on the entrant’s behalf, including the original bilingual guides, software and fictional fixtures. All source material in the image was created for this demonstration. The original work is available under the [Apache License, Version 2.0](LICENSE). External packages retain their own licenses.
