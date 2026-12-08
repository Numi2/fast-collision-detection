# Collision detection on the two Apple GPUs

The largest measured gain was in repeated ST-kNN detector creation. On 32K shear, building a fresh mesh and returning its first contacts fell from 55.4 to 27.3 ms on the M4 Pro and from 445.3 to 21.3 ms on the M6 after the process had initialized Metal. Two further changes reduced synchronous per-frame time and improved recall on the irregular sleeve. All three submissions credit Numan Thabit (@Numi2), whom upstream already lists as a paper co-author for seven earlier merged contributions. [Upstream authors](https://github.com/LuckyIYI/fast-collision-detection/blob/149dc33a753974b044cf053ee772fe79e0456fd1/AUTHORS.md)

## Results by workload

| Workload | macmini · Apple M4 Pro | numi · Apple M6 | Change |
|---|---:|---:|---|
| Warm 32K shear, mesh to first ST-kNN contacts | 55.4 → 27.3 ms | 445.3 → 21.3 ms | Reuse Metal pipelines and defer BVH setup until a caller selects BVH. [PR #38](https://github.com/LuckyIYI/fast-collision-detection/pull/38) |
| Warm 32K fold, mesh through complete ST-kNN trajectory | 86.3 → 51.9 ms | 477.9 → 48.2 ms | Includes construction, every detection and contact readback. [PR #38](https://github.com/LuckyIYI/fast-collision-detection/pull/38) |
| ST-kNN, full synchronous Swift call | 8.1% less time | 17.6% less time | Copy only the emitted pairs into the caller's owned arrays. [PR #39](https://github.com/LuckyIYI/fast-collision-detection/pull/39) |
| BVH8, full synchronous Swift call | 4.1% less at stride 1, 10.7% less at stride 2 | 9.9% less at stride 1, 22.4% less at stride 2 | Measured across 12 scenes and 21 paired trajectory replays. [PR #39](https://github.com/LuckyIYI/fast-collision-detection/pull/39) |
| Irregular sleeve, edge Top-4 recall at hash stride 2 | 90.23% → 92.25% | 90.32% → 92.33% | Rotate edge probes on top of the merged direct-neighbor correction. [PR #35](https://github.com/LuckyIYI/fast-collision-detection/pull/35) |
| Irregular sleeve, GPU time at hash stride 2 | 5.06% less time | 2.87% less time | Across all 12 scenes, time fell 3.70% and 1.41%, respectively. [PR #35](https://github.com/LuckyIYI/fast-collision-detection/pull/35) |

A fresh process still pays the first pipeline compilation. Fresh-process mesh-to-first-contact time for 32K shear was 60.0 → 32.8 ms on macmini and 474.9 → 448.1 ms on numi. Numi used precompiled Metal libraries because its compiler cache was space-constrained, and rebuilding its baseline pipeline states cost about 396 ms per detector. The M6 warm speedup depends on that environment. BVH-only cold startup on macmini measured 66.2 → 65.5 ms over 16 pairs of fresh processes. The two host changes were measured independently, so their percentages should not be added. [Setup measurements](https://github.com/LuckyIYI/fast-collision-detection/pull/38)

The sleeve results isolate what #35 contributes *after* #36. Nine paired sleeve trajectories gave the recall figures. Sixty-four paired trajectories per scene gave the GPU timings. On the other two irregular scenes, stride-2 edge Top-4 rose by 0.39–0.44 percentage points for unstructured fold and 0.24–0.27 for coarse-on-fine contact. The largest positive timing delta on another scene was +0.44% on M6 Fast Flick. A 150-replay repeat measured +0.32% for the candidate and +0.75% for a second copy of the baseline. Both Macs passed all five configurations of the frozen 12-scene scoreboard, with zero invalid contacts. [Rebased contribution](https://github.com/LuckyIYI/fast-collision-detection/pull/35)

For #38, the full sorted BVH contact multisets matched on each Mac across 700 ordinary frame comparisons and 200 backend-switch comparisons. For #39, comparing with a snapshot of the same dispatch verified all four arrays including order, duplicate pairs and retained ownership. This distinction matters because ST-kNN can select different tied candidates on independent runs. [Setup validation](https://github.com/LuckyIYI/fast-collision-detection/pull/38) · [Readback validation](https://github.com/LuckyIYI/fast-collision-detection/pull/39)

## What other recent PRs already cover

| Work | Consequence for this investigation |
|---|---|
| [#20](https://github.com/LuckyIYI/fast-collision-detection/pull/20) and [#28](https://github.com/LuckyIYI/fast-collision-detection/pull/28) | The open Metal PR covers traversal, refit, layout and temporal warm starts. The CUDA warm-start counterpart merged. Another general warm-start proposal would duplicate active work. |
| [#29](https://github.com/LuckyIYI/fast-collision-detection/pull/29), [#30](https://github.com/LuckyIYI/fast-collision-detection/pull/30) and [#33](https://github.com/LuckyIYI/fast-collision-detection/pull/33) | Merged fixes cover repeated centroid keys in the builder, repeated adjacency loads in the edge query and poor internal-node pruning away from the origin. The measurements below include the merged pruning fix. |
| [#31](https://github.com/LuckyIYI/fast-collision-detection/pull/31), [#32](https://github.com/LuckyIYI/fast-collision-detection/pull/32) and [#34](https://github.com/LuckyIYI/fast-collision-detection/pull/34) | Reverse hints are merged. The latest #32 head probes an additional temporal *face* on off-hash steps. #34 targets seedless long-edge crossings across hash cell boundaries. The sleeve work varies which retained *edges* are reused. |
| [#36](https://github.com/LuckyIYI/fast-collision-detection/pull/36) and [#37](https://github.com/LuckyIYI/fast-collision-detection/pull/37) | Ofir Ozeri's merged direct-neighbor correction accounts for the large sleeve vertex recall jump and part of the edge recall jump. His CUDA change makes competing reverse-hint writes atomic. The rebased #35 keeps both. |

## Largest remaining exact-query cost

On frame 12 of the centered 32K fold, BVH8 visited 3.35 million edge nodes and 1.99 million edge leaves and evaluated 3.61 million exact segment distances. The vertex–triangle search evaluated 1.37 million distances. With every coordinate translated by +64, the merged internal-node fix still leaves 15.75 million edge distance evaluations on the fold, 4.4 times the centered count. Shear goes from 2.99 to 9.20 million. These are per-frame diagnostic counts. [Merged BVH8 fix](https://github.com/LuckyIYI/fast-collision-detection/pull/33)

I tested two leaf-level rejections against that implementation. One compares FP32 endpoint bounding intervals. The other computes a squared bounding-box distance against the current Top-K threshold. On translated fold, the interval test increased GPU time by 4.9% on macmini and 8.6% on numi. The distance bound increased it by 4.1% and 3.5%. Both variants preserved every tested contact across 600 frame comparisons per Mac, including duplicate multiplicities and orientation. Both require fetching the candidate endpoints before rejecting them. I kept the experiments in the evidence branch.

The next BVH8 experiment I would prioritize is to encode relative child bounds for each **leaf** during refit. A query could then reject eight edge candidates together before fetching their endpoints. The 4.4× distance-count difference gives this experiment a target. Its end-to-end value remains unmeasured. Compare full refit plus query on centered and translated shear and fold, and require identical directed contact multisets, including ties.

The performance and accuracy figures here come from physical Apple GPUs. The updated CUDA edge kernel also compiled offline to SM80 PTX, and the kernel and engine host translation units compiled to Linux objects. NVIDIA runtime validation remains open. [Raw measurements and reproduction scripts](https://github.com/Numi2/fast-collision-detection/tree/evidence/metal-setup-and-readback)
