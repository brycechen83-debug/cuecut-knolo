# CUT_BOUNDARY | What survives a trim?

Use half-open intervals. Write the exact source rate as p/q frames per second. Convert each endpoint t from milliseconds to the first frame starting on or after t with ceil(t*p/(1000*q)). The exclusive end uses the same ceiling. Intersect the sampled run with [in_frame, out_frame) and subtract in_frame from both retained limits. Keep absolute and relative frame indices for review.

A cue spanning [20,45) trimmed to the window [30,80) becomes [0,15) in the export. Report clipping for a shortened run. Report exclusion when a nonempty run lies outside. A cue ending exactly on the first cut frame stays out. A cue starting on the exclusive end also stays out.

裁剪边界。起点保留，终点排除。先取交集，再从源帧位置减去切入帧号。
