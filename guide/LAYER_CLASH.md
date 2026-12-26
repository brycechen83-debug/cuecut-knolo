# LAYER_CLASH | Which lines compete for the same frame?

This check assumes one caption layer. For each pair of surviving runs [a,b) and [c,d), flag a collision if max(a,c) < min(b,d). Compare every active earlier run against each new start. Checking only the previous line misses long enclosing captions. Intersections outside the finished clip do not count.

For [0,12), [1,3), [3,5) the first conflicts with both other runs. The short runs touch without overlapping. Report both pairs. Review actual placement if the target player supports separate speaker lanes. Never erase a cue to silence the warning.

单轨重叠。相接不算遮挡。长字幕可同时与多条短字幕冲突，逐对报告。
