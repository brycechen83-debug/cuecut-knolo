# FRAME_LOSS | Why did a positive-duration cue disappear?

Check the untrimmed source run first. At 25 fps a frame begins every 40 ms. The cue [1,40) ms contains no frame start. Both converted frame endpoints equal 1. Even a full-length export would drop this cue. By contrast [1,41) includes frame 1 and can survive.

Classify equal sampled endpoints as an unsampled source cue. Keep this separate from a cue that had visible frames but was removed by the chosen window. Flag the source timing for editorial review. Automatically forcing a one-frame duration can cover another speaker or cross a cut.

丢帧字幕。时长为正也可能没有任何帧起点落在区间内。先检查原片，再判断是否被剪掉。
