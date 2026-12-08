# BVH8 edge-leaf pruning and swept contact recovery

Numan Thabit (@Numi2). Two independently reviewable Apple Metal changes based on upstream `f5e11f4586ed38a2d36c60f9717b68872225fdca`. The speed change reads a leaf’s eight ownership IDs together. The accuracy fix returns each distinct contact found by either swept pose. Findings, hardware results, costs and next experiments are in [the report](FINDINGS.md).

## Reproduce on Apple silicon

Use Xcode with the macOS Metal toolchain, Swift, Git and Python 3. From this evidence checkout, run the following in a shell.

```bash
bash repro/build.sh /tmp/fcd-two-poses
bash repro/run.sh /tmp/fcd-two-poses
```

The first command needs a new directory. It checks out the pinned base, applies each independent patch and builds the three production libraries and frozen Suite v3 drivers into separate Swift modules. The default loads the normal bundled Metal source. To use the offline-compiled Metal libraries, set `PRODUCTION_LIBS=/tmp/fcd-two-poses/bin` for the second command. The evidence records that mode on numi and runtime Metal compilation on macmini. Results are written under `bin/results`. An `OUT` environment variable can select another absolute directory.

The local Swift and Python regression paths run from the patched source in the build directory.

```bash
cd /tmp/fcd-two-poses/swept
swift test -c release
swift build -c release --product FastCollisionC
python3 -m unittest discover -s python -p 'test_*.py'
```

The Python tests require NumPy. The swept fixture builds independent midpoint and endpoint reference lists. Swift covers standalone calls, raw counts, skipped steps, explicit limits and direct Metal encoding. Python checks the sized C entry point and configured caps through the public detector.

## Replays and timing

`raw/*-speedtim.json` contains 53 interleaved 25-frame replays per revision, scene, stride and placement. Each revision keeps its own engine state. The reported time is the median of per-replay means, with skipped frames included at zero GPU cost. Percentage changes are the median of paired percentage changes, which can differ from percentages computed from two separately reported medians. The Metal command buffer includes refit, traversal and swept work. Initialization and CPU readback have a separate measure in `*-life.json` and `*-sweplife.json`. Those timings include a fresh CollisionMesh, detector and 25 synchronous calls returning actual Swift arrays. Pipeline compilation is warmed. Frames are generated before timing.

`*-exact.json` and `*-moving-equal.json` compare complete sorted directed VT and EE multisets between the speed branch and upstream. The moving comparison gives both revisions room for the whole append stream. `*-unions.json` checks the swept result against a set constructed from upstream with room for both passes. The legacy capacity result must be a subset, with the subset check recorded separately. `*-oracle.json` and `*-fastoracle.json` report tie-aware hits and denominators against the frozen exact CPU oracle. Margins from the oracle are measured at the repository's evaluation steps. A fixed +64 shifts all coordinates by +64. With MOTION=1 the offset is applied gradually over the trajectory as (x, −x, x/2).

The `stock-*` files contain Suite v3 Markdown and JSON for all five configurations. `score-*` repeats rotate the revision order across fresh processes. The 41-replay `controls` files interleave revisions on the centered suite. `stack` evaluates both patches applied together against the swept patch alone. The published measurements are for Metal.

## Reproduce packet experiments

After the production build, the following commands run the within-SIMD-group packet prototypes and vector-ID variants. The experimental host driver is pinned separately and has switches for layouts that were discarded. Raw packet screening results sit beside the production replays.

```bash
bash repro/experiments/build.sh /tmp/fcd-two-poses
cd /tmp/fcd-two-poses/bin
SHADERS=release,packet,packet4,packet8,cache,cachedir,cacheids MODE=time FRAMES=25 REPS=7 STRIDES=1 OFFSETS=0,64 ./Lab packets.json
SHADERS=release,lock4,lock8,leafleaf,leafdense,leafalways MODE=time FRAMES=25 REPS=7 STRIDES=1 OFFSETS=0,64 ./Lab sharing.json
```

To reproduce the combined-patch check, copy the swept source tree to a new directory, apply `repro/leaf-mask.patch` there, and use that directory as `SOURCE_SPEED` when running `production.py` from the build directory. Use `ARMS=swept,speed MODE=equal MOTION=1 SCENES=all OFFSETS=0,0.0625,64 STRIDES=1,2 ./Replay comparison.json` from `bin`. File integrity can be checked with `shasum -a 256 -c SHA256SUMS` from the evidence directory.

To repeat the five additional stock scoreboard rounds in their original order, run `bash repro/repeat-score.sh /tmp/fcd-two-poses`. To count distinct midpoint owners with all eight partners also in the endpoint Top-K, copy `repro/overlap.swift` into the build directory and run `python3 /absolute/path/to/repro/overlap-build.py` from there. Then run `./bin/Overlap overlap.json`. The driver first compares the union of both independently reconstructed poses against the integrated swept result. An owner counted in `fullShared` gives a lower bound on cases where rescoring could initialize a finite K-th radius.

The PR #45 comparison used its public head `11e9eaa2e12ed003d7cad6434a1f9b32d84812b6` as `SOURCE_SPEED`, with `MODE=equal ARMS=baseRoom,speedRoom SCENES=32K OFFSETS=0,64 STRIDES=1,2`. The file `review45-32k.json` records frame-level ID differences on an Apple M4.

The Python compatibility check loaded the updated wrapper against the baseline-capacity Metal library lacking the sized symbols. All three pre-existing Python regressions passed through the fallback. To reproduce, redirect `fast_collision._find_library` to the upstream release dylib before importing the two existing test modules.
