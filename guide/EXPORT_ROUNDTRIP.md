# EXPORT_ROUNDTRIP | Can millisecond captions recover the cut frames?

For relative frame index k and rate p/q, serialize each edge as floor(k*1000*q/p) milliseconds. Decode the emitted integer with the same ceiling used for frame sampling. Require both decoded edges to equal the intended relative frame indices. Use integer operations throughout.

At 24 fps, relative frame 1 begins at 41 and two thirds ms. Rounding to 42 decodes to frame 2. Writing 41 decodes to frame 1. Flooring removes less than one millisecond, which is less than one whole frame at every supported rate. This guarantees a round trip under this sampling contract. A player that rounds to nearest frame or measures continuous time needs separate validation.

回读校验。毫秒向下取整，再按帧起点规则读回。导出前后帧号必须一致。
