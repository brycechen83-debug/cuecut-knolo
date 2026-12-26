# CUE_IDENTITY | Can these captions be traced back to the source?

Before sampling, require one nonempty string id per cue, unique in the track, and nonblank text. Begin and end are integer milliseconds on the source timeline. Require 0 <= start_ms < end_ms. Input starts are nondecreasing. Two speakers may start together, so tied starts are valid at ingest.

Repeated text is common in edited interviews. Two cues both reading “Wait” at different times must retain separate ids. A repeated id or decreasing start stops the conversion. Repair the source data before calculating any partial output. For private footage, report cue indices and reasons without copying dialogue into logs.

字幕标识。相同台词可以重复出现，编号必须唯一。时间倒序或编号冲突时先校对原轨。
