# BVH8 edge-leaf pruning on two Apple GPUs

Numan Thabit (@Numi2) compared eight-edge leaf bounds, subtree ownership and Top-K pruning on the physical Apple M4 Pro and M6. The raw data and harness cover centered and translated shear and fold, all twelve Suite v3 trajectories, moving origins, small hierarchies and disconnected patches.

The upstream baseline for the production change is `7ec3dbe`, including merged PR #35. The earlier screening harness started on `cd62d73`. The two revisions have identical BVH8 Metal source and the same BVH8 encoding and dispatch. The normal scoreboard and construction runs used the newer revision. [Production patch](https://github.com/Numi2/fast-collision-detection/commit/eeed823d5494462b4ce443678af2759a12dd7bc0)

## Reproduce

An Apple GPU, Swift, Xcode Metal command-line tools, Git and Python 3 are required. The script builds the current production comparison and selected experimental shaders in a fresh directory. Set `SHADERS_TO_BUILD` to choose different entries from `repro/shaders`.

```sh
bash repro/build.sh /tmp/fcd-leaf-bench
cd /tmp/fcd-leaf-bench/bin
SHADERS=base,ship OFFSETS=0,64 STRIDES=1,2 FRAMES=25 REPS=53 MODE=time ROOM=1 ./lab timing.json
SHADERS=base,ship OFFSETS=0,64,-64 STRIDES=1,2 FRAMES=99 SCENES=all MODE=equal ROOM=1 ./lab pairs.json
SHADERS=base,local,idrad,keeptree COUNTS=1 ./profile counts.json
SHADERS=base,local,idrad,keeptree REPS=12 ./profile stages.json
```

For the native scoreboard and full constructor-to-trajectory measurement, run `python3 /path/to/repro/native.py` from the generated build directory. It produces separate baseline and candidate executables under `native-bin`. The M4 Pro used ordinary bundled shader compilation. On the M6, set `LIBDIR` to the absolute path of the generated `bin` and `SHADER=base` or `SHADER=ship` to use the same source precompiled to Metal libraries.

## Reading the measurements

- **Timing.** `primary` uses 53 paired trajectories and `reverse` uses another 35 with the arm, offset and stride order reversed. Timing starts at the GPU command buffer carrying the ordinary BVH8 dispatches. It includes the lower and upper refit, vertex–triangle and edge–edge queries and any swept refreshes. All frames count, including the zero-GPU-cost reused frames at stride 2. Each replay resets both engines. After one discarded warm-up, dispatch order alternates by frame and replay. Each headline value is the median of the per-replay mean GPU times. Percentage changes are calculated per paired replay before taking the median. `ROOM=1` gives both arms room for both potential swept outputs. The unmodified scoreboard uses default capacities.
- **Contact equality.** `MODE=equal` sorts directed vertex–triangle and edge–edge pairs, preserving multiplicity. Each frame checks both types and records whether a raw count exceeded capacity. `validate-mixed` moves a whole mesh through space, while `twins` moves disconnected patches to opposite offsets. `mismatches` names the failed experimental arms.
- **Profiling.** `counts` is a separate instrumented frame-12 run. The diagnostic shader counts node visits, leaf visits and exact distance tests. `stages` measures four separate encoders with timestamp counters. The resolved intervals in the first four fields are nanoseconds on these GPUs, as cross-checked against the split command buffer duration in the fifth field. Use their ratio for stage shares or divide by one million for milliseconds. The legacy `tickMS` sample-clock field is unrelated to the resolved nanosecond intervals.
- **Construction.** `life` runs the real Swift initializer and all 25 detections. Four process rounds alternate baseline/candidate order, discard each scene's warm-up and record seven constructions per round. `setupMs` covers detector construction and `lifetimeMs` includes mesh construction and synchronized GPU work.
- **Variants.** `base` is upstream. `ship` is the production patch. `owners` adds maximum original edge IDs per subtree. `dynamic` tightens internal FP32 pruning after Top-K fills. `idrad` combines these two in the experimental host. `local` keeps one FP32 anchor per eight-edge leaf; `block` shares an anchor across 512 edges. `side` and `leafsq` add a local FP16 leaf alongside the existing tree. `exactleaf` uses FP32 leaf distance bounds. `keeptree` and `single` also rebase internal edge bounds, and `guarded` retains a second copy of the tree for mixed coordinate ranges.
