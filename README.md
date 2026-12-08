# Apple Metal detector setup, contact readback and ST-kNN integration

Measurements on Apple M4 Pro (16 GPU cores) and Apple M6 (12 GPU cores) against Suite v3 at `7947feef33b28eebd71503308e828cee6b5a2a00`. The two independent contributions are credited to Numan Thabit (@Numi2). Ofir Ozeri (@eDeveloperOZ) authored the direct-neighbor change in PR #36. The integration experiment combines that change with the edge search in PR #35.

## Reproduce

Run from this checkout on an Apple GPU with Xcode, the Metal command-line tools, Swift and Python 3.

```sh
bash repro/build.sh /tmp/fcd-metal-experiment
cd /tmp/fcd-metal-experiment
SCENES=32K BACKEND=st REPS=4 bin/base/lab setup-base.json
SCENES=32K BACKEND=st REPS=4 bin/after/lab setup-after.json
SCENES=all BACKEND=bvh STRIDE=2 MODE=equal bin/after/lab bvh-pairs.json
SCENES=32K BACKEND=bvh STRIDE=2 MODE=switch bin/after/lab switched.json
REPS=21 bin/read/lab read-time.json
MODE=verify bin/read/lab read-verify.json
VARIANTS=base,p35,p36,joint REPS=5 bin/cross/lab quality.json
VARIANTS=base,p35,p36,joint REPS=36 MODE=time bin/cross/lab time.json
```

M4 Pro used the runtime Metal compiler for setup, readback, and the official score script. M6 used precompiled Metal libraries because its system volume was too full for the runtime Metal compiler cache. Set `LIBDIR="$PWD/bin/lib"` to use that path. Cross-PR tests used precompiled libraries on both devices.

## How to read the measurements

- **Setup.** Four independent process rounds alternate baseline/candidate launch order. Each process builds a new mesh, engine and trajectory four times per scene. The label “warm” uses trials 1–3 per scene from each of the four rounds. The first detector in a process pays the cold pipeline cost. GPU allocation is the change in Metal’s `currentAllocatedSize` across engine construction. `meshToFirstMs` includes mesh construction, engine setup, first-frame detection, synchronization and pair readback. `trajectoryMs` includes those costs and every frame of the trajectory.
- **Readback.** Each baseline/candidate replay uses the corresponding real Swift `detect` implementation and independent engine state. The two engines alternate execution order by detection and replay, with one discarded warm-up and five excluded initial frames. Each timed interval ends when the caller receives the owned arrays. Reported suite percentage is the median relative change of the sum of the twelve per-scene mean wall times over 21 paired trajectories. `gpu` contains the separate hardware command-buffer times.
- **Correctness.** `*-bvh-equal-*` and `*-switch-*` contain SHA-256 of the sorted complete directed VT and EE multisets, with room for both swept samples. `read-verify` compares all four returned arrays with independent snapshots of the same GPU dispatch and checks that previously returned arrays survive subsequent frames. `CAP=0` tests caller limits of one VT and two EE pairs. `CAP=3` tests oversized buffers. Official scoreboards use the repository's normal defaults and frozen oracle. Grid hash and ST-kNN can return different tied IDs between independent replays.
- **ST-kNN.** Each pull-request arm uses its original buffer bindings. The local joint arm uses #36's VT kernel and strict crease predicate, #35's rotating probes on high-valence meshes, and the #36 EE kernel elsewhere. Quality figures use five independent replays against the frozen tie-aware three-substep oracle. Full-suite GPU timings use 36 paired replays with one warm-up. The follow-up kernels in `repro/low.py` optimize the ordinary-valence paths while preserving the direct-neighbor predicate.

The `raw/` files give the underlying frame times, digests and scores. Run `python3 repro/metrics.py` from this checkout to regenerate the main comparisons.

## Rebased edge discovery and BVH8 leaf tests

[Cross-PR findings and benchmark results](FINDINGS.md) cover the three independent submissions. The new two-arm ST-kNN comparison uses merged upstream `149dc33` and rebased PR #35 `07b8760`. The earlier cross-PR arms are retained for comparison. For the shipped candidate, use the files containing `rotate` in their names. The 64-replay confirmation uses the opposite arm order from the initial 40-replay screen. The confirmation is the primary timing result. The `rotate-repeat` files add an independently initialized copy of the baseline. Pristine harness rebuilds were smoke-tested on a third Apple GPU.

```sh
bash repro/build-probes.sh /tmp/fcd-edge-discovery
cd /tmp/fcd-edge-discovery
SCENE=Sleeve REPS=9 VARIANTS=base,stream ./bin/rotate/lab sleeve.json
REPS=6 VARIANTS=base,stream ./bin/rotate/lab all-scenes.json
MODE=time REPS=64 VARIANTS=stream,base ./bin/rotate/lab timing.json
VARIANT=stream ./bin/rotate/score --json scoreboard.json
```

The exploratory BVH8 tests use pinned upstream Metal source and the frozen geometry, alternating-order timing and directed-multiset comparison harness from the world-space investigation. The `*-ee-counts.json` files are the earlier instrumented frame-12 traversal counts. The `*-leaf-*.json` files are the new trials.

```sh
bash repro/build-leaf.sh /tmp/fcd-leaf-rejections
cd /tmp/fcd-leaf-rejections/leaf
SHADERS=control,interval,lower STRIDES=1 OFFSETS=0,64 REPS=19 FRAMES=25 MODE=time ./lab times.json
SHADERS=control,interval,lower STRIDES=1,2 OFFSETS=0,8,64 FRAMES=25 MODE=equal ./lab pairs.json
```
