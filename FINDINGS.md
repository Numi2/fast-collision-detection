# BVH8 edge-leaf speed and swept contact recovery

Numan Thabit (@Numi2), December 8, 2026. Tested on Apple M4 Pro (macmini) and Apple M6 (numi). The pinned upstream parent was `f5e11f4`, including the merged relative-bounds change. [PR #41](https://github.com/LuckyIYI/fast-collision-detection/pull/41)

[Leaf ID pruning pull request](https://github.com/LuckyIYI/fast-collision-detection/pull/46) · [Swept contact recovery pull request](https://github.com/LuckyIYI/fast-collision-detection/pull/47)

## Where the changes paid off

On both GPUs, moving 32K fold had 7,546 missed edge Top-4 slots at evaluation frame 15. The swept fix cut that to **8** (385,688 of 385,696). Across all three evaluation frames, edge Top-4 recall rose from **99.312% to 99.988%** on fold. The speed change lowered centered stride-one fold GPU time from **1.568 to 1.502 ms** on macmini and **1.789 to 1.690 ms** on numi. These results measure the two changes independently.

## Leaf ownership tests

BVH8 assigns an edge pair to the lower original mesh edge ID. A spatially sorted leaf can pass its subtree and geometric bounds while several of its eight slots still have ineligible owners. The edge query now reads all eight original IDs in two contiguous uint4 loads and intersects their ownership bits with the geometric mask. Only the surviving slots fetch edge records and endpoints. Traversal order, tie behavior and refit work are preserved.

The extra immutable table occupies 32 bytes per leaf (about 377 KiB for 32K fold), lives at the end of the existing edge-record buffer, and is populated when the BVH is built. The same kernel serves current and predicted poses.

Median of 53 paired 25-frame trajectories following warm-up, including GPU refit and query. Stride 2 averages over every simulation step. Each percentage is the median paired change. Fixed +64 translates all three axes.

| GPU | 32K scene | Fixed offset | Stride 1, ms | Stride 2, ms |
| --- | --- | --- | --- | --- |
| M4 Pro | Shear | 0 | 1.334 → 1.313 (-1.6%) | 0.865 → 0.854 (-1.3%) |
| M4 Pro | Shear | 64 | 1.684 → 1.658 (-1.5%) | 1.028 → 1.015 (-1.3%) |
| M4 Pro | Fold | 0 | 1.568 → 1.502 (-4.2%) | 1.187 → 1.149 (-3.2%) |
| M4 Pro | Fold | 64 | 2.003 → 1.939 (-3.2%) | 1.411 → 1.371 (-2.8%) |
| M6 | Shear | 0 | 1.489 → 1.459 (-2.5%) | 0.967 → 0.933 (-5.8%) |
| M6 | Shear | 64 | 1.793 → 1.771 (-2.1%) | 1.085 → 1.069 (+0.1%) |
| M6 | Fold | 0 | 1.789 → 1.690 (-3.7%) | 1.361 → 1.310 (-2.7%) |
| M6 | Fold | 64 | 2.167 → 2.125 (-2.1%) | 1.655 → 1.541 (-5.8%) |

**Pair identity.** Each GPU matched upstream on 3,500 complete frame comparisons across all 12 scenes, including fixed 0/+64/−64 placements and translations moving to 0.0625 or 64. Both vertex–triangle and directed edge–edge lists were sorted before comparison. The moving comparison supplied room for both swept passes on both revisions to avoid comparing schedule-dependent truncation.

## Swept contact recovery

On a fast amortized BVH8 frame both predicted poses append up to K partners per owner into a global allocation sized for one pose. Repeated pairs consume capacity, and distinct pairs near the end of the append stream can disappear. On moving 32K fold, enough space for both poses exposes thousands of additional oracle-relevant contacts.

The midpoint records each owner’s emitted span. The endpoint removes only partner IDs already present in that span before reserving additional slots. Swift-owned results and the sized C/Python path can hold both lists. Explicit pair budgets still cap writes. Existing unsized C calls and the original capacity getter retain their published copy limits. GPU encoders use the capacity of caller-provided buffers by default.

Percent recall against the frozen exact CPU oracle, averaged over the official evaluation steps with the repository’s three-frame window. The ramp adds (x, −x, x/2) over 24 intervals. Each comparison uses the same coordinates and motion history.

| GPU | 32K scene | Motion ramp | Edge Top-4 % | Critical edge % | Vertex–triangle Top-4 % |
| --- | --- | --- | --- | --- | --- |
| M4 Pro | Shear | 0.0625 | 98.910 → 99.947 | 97.365 → 99.985 | 99.535 → 99.878 |
| M4 Pro | Fold | 0.0625 | 99.312 → 99.988 | 99.829 → 100.000 | 99.923 → 99.961 |
| M4 Pro | Shear | 64 | 98.929 → 99.949 | 97.577 → 99.984 | 99.491 → 99.881 |
| M4 Pro | Fold | 64 | 99.319 → 99.986 | 99.829 → 100.000 | 99.919 → 99.966 |
| M6 | Shear | 0.0625 | 98.958 → 99.947 | 97.466 → 99.985 | 99.547 → 99.878 |
| M6 | Fold | 0.0625 | 99.312 → 99.988 | 99.829 → 100.000 | 99.923 → 99.961 |
| M6 | Shear | 64 | 98.968 → 99.949 | 97.716 → 99.984 | 99.503 → 99.881 |
| M6 | Fold | 64 | 99.319 → 99.986 | 99.829 → 100.000 | 99.919 → 99.966 |

Across 2,100 frame comparisons per GPU, the default swept result was exactly the distinct union of the two sufficiently sized upstream passes and contained no duplicate pairs. Finite-budget upstream results were always subsets of that reference. Additional K=12/stride-three and K=5 tests added 130 frames on each GPU. A final build rechecked 300 moving and stationary 32K frames per GPU. Across 98 oracle evaluations per Mac, the full union matched the sufficiently sized upstream reference for windowed and instantaneous recall on every measured metric.

**Cost.** Auto-sized 32K fold with K=8 adds 7.87 MiB for the four output arrays plus a lazy 0.98 MiB of midpoint spans. The reporting caps for the original unsized pointer API are preserved. Python and the sized C API can retrieve the full union. User-specified hard capacities still apply.

| GPU | 32K scene | Motion ramp | Stride 2, ms |
| --- | --- | --- | --- |
| M4 Pro | Shear | 0 | 0.866 → 0.867 (+0.2%) |
| M4 Pro | Shear | 0.0625 | 1.648 → 1.673 (+1.5%) |
| M4 Pro | Shear | 64 | 2.279 → 2.320 (+1.8%) |
| M4 Pro | Fold | 0 | 1.189 → 1.191 (+0.2%) |
| M4 Pro | Fold | 0.0625 | 2.278 → 2.315 (+1.7%) |
| M4 Pro | Fold | 64 | 3.178 → 3.233 (+1.7%) |
| M6 | Shear | 0 | 0.934 → 0.928 (+1.3%) |
| M6 | Shear | 0.0625 | 1.994 → 1.934 (-3.3%) |
| M6 | Shear | 64 | 2.712 → 2.734 (-0.8%) |
| M6 | Fold | 0 | 1.360 → 1.378 (+7.0%) |
| M6 | Fold | 0.0625 | 2.784 → 2.858 (+0.4%) |
| M6 | Fold | 64 | 3.868 → 3.870 (+0.1%) |

This table uses 35 interleaved replays per revision. A ramp of zero leaves the original animated scene in place. macmini measured 1.5–1.8% additional GPU time on the moving 32K cases. Timing on numi was more variable, including +7.0% for centered stride-two fold and −3.3% for shear moving to 0.0625.

## Twelve-scene controls

| GPU | Revision | Stride 1, sum ms | Stride 2, sum ms |
| --- | --- | --- | --- |
| M4 Pro | Leaf IDs | 6.000 → 5.716 (-4.7%) | 4.062 → 3.880 (-4.5%) |
| M4 Pro | Swept union | 6.000 → 5.998 (-0.0%) | 4.062 → 4.072 (+0.3%) |
| M6 | Leaf IDs | 6.451 → 6.218 (-3.3%) | 4.357 → 4.167 (-4.8%) |
| M6 | Swept union | 6.451 → 6.496 (-0.6%) | 4.357 → 4.506 (+1.9%) |

These are paired changes in the sum of per-scene GPU milliseconds over 41 centered trajectories. The leaf ID change added 0.6% and 0.8% on macmini and numi, respectively, for coarse X-crossing at stride one. On 32K shear at fixed +64 on numi, the stride-two paired change was +0.1%. Suite v3 passed all five configurations on each machine. All per-scene invalid counts were zero. Standard-suite recall and bloat for both BVH8 rows matched upstream. The accuracy gain was on the extra moving trajectories. The independent one-run-per-revision stock M6 stride-two result varied from 3.811 ms on upstream to 4.061 ms on the speed branch. The per-frame interleaving in the controls reduces sensitivity to clocks and thermals.

## Mesh construction and 25 synchronous calls

Elapsed milliseconds include constructing a fresh mesh and engine, the full 25-step animation, GPU synchronization and production Swift output-array copies. Pipeline compilation was warmed. We ran 17 paired trajectories for the speed change and 15 for the swept change. Full stride-two timing is in the accompanying JSON.

| GPU | Revision | 32K scene | Offset | Stride | Total ms | Paired time change |
| --- | --- | --- | --- | --- | --- | --- |
| M4 Pro | Leaf IDs | Shear | 0 fixed | 1 | 100.2 → 99.6 | -0.4% |
| M4 Pro | Leaf IDs | Shear | 64 fixed | 1 | 108.0 → 107.5 | +0.1% |
| M4 Pro | Leaf IDs | Fold | 0 fixed | 1 | 107.1 → 106.3 | -0.3% |
| M4 Pro | Leaf IDs | Fold | 64 fixed | 1 | 117.9 → 116.4 | -1.5% |
| M4 Pro | Swept union | Shear | 0.0625 ramp | 2 | 107.5 → 108.1 | +0.6% |
| M4 Pro | Swept union | Fold | 0.0625 ramp | 2 | 125.2 → 125.9 | +0.8% |
| M6 | Leaf IDs | Shear | 0 fixed | 1 | 89.9 → 92.0 | -0.4% |
| M6 | Leaf IDs | Shear | 64 fixed | 1 | 97.7 → 106.0 | +5.4% |
| M6 | Leaf IDs | Fold | 0 fixed | 1 | 98.7 → 104.0 | +7.0% |
| M6 | Leaf IDs | Fold | 64 fixed | 1 | 115.6 → 108.2 | -7.0% |
| M6 | Swept union | Shear | 0.0625 ramp | 2 | 109.6 → 111.2 | +1.9% |
| M6 | Swept union | Fold | 0.0625 ramp | 2 | 123.5 → 125.7 | +1.1% |

## Repeated stock scoreboard

Median summed GPU ms over six fresh invocations of the unmodified Suite v3 driver per revision on each Mac. All six revision orders were exercised. The raw Markdown and JSON retain every run.

| GPU | Revision | Stride 1, sum ms | Stride 2, sum ms |
| --- | --- | --- | --- |
| M4 Pro | Upstream | 6.761 | 4.671 |
| M4 Pro | Leaf IDs | 6.413 | 4.657 |
| M4 Pro | Swept union | 6.683 | 4.947 |
| M6 | Upstream | 6.165 | 3.897 |
| M6 | Leaf IDs | 5.839 | 3.795 |
| M6 | Swept union | 6.050 | 3.966 |

**Combined patches.** Both patches applied together matched the swept-only result on all 2,100 frame comparisons per GPU across the 12 scenes, both strides and three motion ramps. The speed tables compare each change to upstream independently.

## Why shared leaf packets lost

With four or eight query lanes staging a candidate leaf’s endpoints in threadgroup memory, stride-one 32K fold was **7.1–11.9% slower on macmini** across centered/+64 runs. Forcing neighboring queries to traverse together was 81.6–135.9% slower on macmini and 88.1–145.3% slower on numi. Storing each candidate’s endpoints together during refit also cost 2.3–3.9% on macmini fold. The packed ownership test avoids synchronization and rejects slots before the existing endpoint gather.

## Highest-value next experiment

**Tighten only the second swept traversal using the midpoint’s partners.** On the 0.0625 ramp, edge partner overlap between the two predicted poses measured 86.0–92.6% on shear and 87.8–91.0% on fold, across the three evaluation frames. Here overlap means twice the number of common IDs divided by the sum of the two list sizes. At fixed topology the swept fix already records the midpoint spans. Re-evaluate those candidates at the endpoint and use the farthest qualifying distance as a conservative starting radius only when there are K distinct valid partners. Preserve the original child visitation and the rule for ties when pruning. The performance gate is the entire fast frame, including both refits and the new distance work. The correctness gate is equality of the complete directed output, including tied partners. These measurements establish candidate overlap. The speed of this experiment is unmeasured.

An independent reconstruction of each pose reproduced the integrated contact union in all 24 sampled VT/EE comparisons on each GPU. On the 0.0625 fold ramp, **45.1–58.5% of all edge owners retained all eight identical Top-K partners at the endpoint**. The equivalent lower bound on shear was **2.0–14.0%**. Additional midpoint partners may still be within radius after dropping out of the endpoint Top-K. This makes fold the first workload for a prototype.

PR #45, opened during these measurements, already implements a previous-frame Metal warm start and explicitly disables it for the second swept pass. The author reports a stride-one speed gain and changed pair identities at ties. On a third Apple M4, an independent A/B replay of its published head (`11e9eaa`) differed from upstream on 167 of 200 frame comparisons for the two 32K scenes, fixed 0/+64 and both strides. This records ID differences only. Distance and recall were outside this comparison. PR #20 also explores temporal warm starts and layout. PR #44 addresses near-parallel distance conditioning. The proposed experiment specifically targets within-frame reuse and exact tied contact IDs. [PR #45](https://github.com/LuckyIYI/fast-collision-detection/pull/45) · [PR #20](https://github.com/LuckyIYI/fast-collision-detection/pull/20) · [PR #44](https://github.com/LuckyIYI/fast-collision-detection/pull/44)

The new swept entry point and the leaf layout target Metal. CUDA validation and a port of the swept output change remain open. The M4 Pro used runtime-compiled production shaders. The M6 used the matching offline-compiled Metal libraries. [Benchmark source, patches and raw results](https://github.com/Numi2/fast-collision-detection/tree/evidence/bvh8-swept-union-leaf-masks)
