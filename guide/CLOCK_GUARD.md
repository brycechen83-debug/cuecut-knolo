# CLOCK_GUARD | Which frame clock should the cutter use?

Use a constant frame rate (CFR) cut on a zero-origin timeline. Read the source rate as a positive integer string or a positive exact fraction string between 1 and 240 fps. Require integer frame limits with 0 <= in_frame < out_frame. Frame indices are zero based. A caption is sampled at each frame start.

If the only information is a rounded display label such as 29.97, request the actual stream ratio. At one hour, the first sample at or after the boundary has index 107893 at 30000/1001 fps and 108000 at 30 fps. A timecode label is not a frame index. Reject variable frame rate (VFR), speed ramps and unknown offsets for this workflow. Map those sources to presentation times first.

帧率校验。按原始分数计算，不能拿显示的小数猜时钟。变帧率或变速素材先建立时间映射。
