# BVH8 edge-leaf pruning on Apple M4 Pro and M6

**Translated 32K fold used 43.8% less GPU time on macmini and 43.0% less on numi, with refit included.** Centered fold improved 16.8% and 14.3%. The changes and benchmarks are credited to **Numan Thabit (@Numi2)**. [Upstream PR #41](https://github.com/LuckyIYI/fast-collision-detection/pull/41) · [Benchmark sources and raw data](https://github.com/Numi2/fast-collision-detection/tree/evidence/bvh8-metal-leaf-pruning)

## What shipped

The first commit records the largest original edge ID below each child. A query can discard an entire child if none of its edges can own the pair. Once Top-K fills, the existing FP32 internal filter tightens to the current radius. The second commit encodes the edge leaf and internal bounds in an additional FP16 tree relative to a rounded mesh vertex. The refit writes relative bounds when the reference is far enough from zero to lose useful half precision. Each group of queries checks whether its endpoints fit the local frame at the requested resolution. Other groups use their ordinary world-space bounds. The traversal preserves the original first-child rule for equal-distance contacts.

## Centered and translated trajectories

The baseline was upstream `7ec3dbe`. The final patch is `aaa022f`. The primary timing uses the standard fused Metal dispatch, default output capacities and 53 paired 25-frame trajectories after warm-up. Both revisions run each frame and rotate dispatch order. Times are the median of the per-trajectory mean GPU times. The percentages are medians of paired changes. Each +64 translates all three coordinates. Stride 2 includes reused frames and extra swept refits when triggered.

| GPU | 32K scene | Offset | Stride 1, GPU ms | Paired time change | Stride 2, GPU ms | Paired time change |
|---|---|---:|---:|---:|---:|---:|
| M4 Pro | Shear | +0 | 1.496 → 1.334 | -10.8% | 0.952 → 0.867 | -8.9% |
| M4 Pro | Shear | +64 | 2.156 → 1.682 | -22.0% | 1.269 → 1.028 | -19.0% |
| M4 Pro | Fold | +0 | 1.880 → 1.565 | -16.8% | 1.421 → 1.187 | -16.4% |
| M4 Pro | Fold | +64 | 3.561 → 2.001 | -43.8% | 2.243 → 1.410 | -37.2% |
| M6 | Shear | +0 | 1.713 → 1.482 | -11.3% | 1.049 → 0.953 | -9.7% |
| M6 | Shear | +64 | 2.354 → 1.866 | -20.6% | 1.389 → 1.129 | -16.1% |
| M6 | Fold | +0 | 2.124 → 1.850 | -14.3% | 1.589 → 1.392 | -15.2% |
| M6 | Fold | +64 | 4.010 → 2.267 | -43.0% | 2.637 → 1.625 | -37.7% |

The 41-replay centered twelve-scene comparison reduced summed per-frame GPU time by 10.1% on M4 Pro and 8.9% on M6. Coarse-on-Fine took 0.9% longer on M4 Pro and 5.4% longer on M6. On M6, 10K Unstructured Fold took 2.2% longer. The M6 has more timing variability. The cost of the second tree is 1.27 MiB for shear and 1.26 MiB for fold. The subtree ownership table adds 54.4 KiB and 53.9 KiB respectively.

| Translated fold, native wall time | Mesh construction | Detector construction | Mesh, detector and all 25 synchronous frames |
|---|---:|---:|---:|
| M4 Pro | 21.24 → 21.18 ms | 30.36 → 30.63 ms | 157.40 → 116.61 ms |
| M6 | 17.40 → 17.53 ms | 33.94 → 34.13 ms | 149.89 → 107.60 ms |

Each wall-time median covers 28 fresh meshes and detectors per revision. Four process rounds alternated revision order. Both Macs passed the five official Suite v3 configurations with zero invalid pairs. The native M4 Pro loaded the bundled Metal source. The M6 ran libraries precompiled from the same production source. For the exact BVH8 configuration the official sum of GPU times went from 6.984 to 6.583 ms on M4 Pro and 6.610 to 6.340 ms on M6. The published BVH8 quality metrics stayed identical.

## How much the bounds reject

| Frame 12 on translated 32K fold | Nodes visited | Leaves visited | Exact edge-distance calls |
|---|---:|---:|---:|
| Upstream | 5,789,801 | 3,950,523 | 15,747,400 |
| FP32 origin per eight-edge leaf | 5,789,801 | 3,950,523 | 3,507,459 |
| Subtree ownership alone | 3,943,050 | 2,389,363 | 15,747,400 |
| Ownership plus tightening Top-K radius | 2,732,581 | 1,453,964 | 9,114,888 |
| Both production commits | 2,433,776 | 1,222,624 | 3,610,656 |

The per-leaf origin eliminated 77.7% of exact distances but visited every original leaf. It improved translated fold by 7.7% on M4 Pro and 12.4% on M6, while centered fold slowed 4.2% and 4.8%. Sharing the origin across the tree let traversal prune earlier. The final code eliminated 69.0% of leaf visits and 77.1% of exact distances on translated fold. Translated shear fell from 9,199,262 to 2,877,641 exact calls. The event counts matched on both GPUs.

A prototype that replaced the world tree with a single relative tree was 17.4× slower than the first commit on M4 Pro and 23.8× slower on M6 when two 8K shear patches were translated to opposite ±256 locations. The retained world tree lets each query group use the more suitable frame. On that same stress case, the final revision improved time versus the first commit by about 4% on each Mac. Tightening both face and edge bounds in an earlier prototype also changed a tied triangle ID. The production relative frame applies only to edges.

## Contact identity and output capacity

The complete directed vertex–triangle and edge–edge multisets matched upstream in all 2,100 fixed-position-offset frame comparisons per Mac, covering the twelve deforming scenes at 0, +64 and −64, strides 1 and 2, with default capacities. An additional 700 moving-translation comparisons per Mac matched when the buffers could hold both swept passes. Partial leaves, two independently moving islands, coordinates beyond finite FP16 and Top-K 12 at stride 3 were also exercised. The Swift tests cover a fourth-place tie and patches moving between coordinate frames.

When a rapid translation triggered both swept passes, 254 of 700 comparisons per Mac reached the default output limit. With two unchanged upstream engines, the bounded pair subsets differed on 233 frames on M4 Pro and 254 on M6. The baseline/candidate comparison differed on 250 and 254 frames respectively. Doubling capacity gave identical full results on all 700 frames for both controls and candidates. The fixed-offset corpus had zero clipped frames.

## Where to go next

**Performance. Share candidate-leaf loads across neighboring query edges.** The final edge–edge kernel still took 1.01 ms on centered fold on M4 Pro and 1.00 ms on M6. On +64 fold it took 1.11 and 1.21 ms, versus 0.95 and 0.89 ms for vertex–triangle traversal. Both refit stages together took just 0.075 and 0.083 ms on translated fold. These are separate stage-counter measurements.

An instrumented replay marked each directed (query leaf, candidate leaf) in an exact bitmap. On +64 fold at frame 12, 1,222,624 edge-leaf visits covered only 273,633 distinct directed leaf pairs, or 4.47 visits per pair. Shear had 1,095,688 visits to 228,655 directed pairs, or 4.79 visits per pair. Both devices agreed. Try a packet of eight spatially adjacent query edges that shares each candidate leaf's bounds and endpoints while retaining each query's Top-K radius and tie order. Grouping could increase work for divergent query lanes, and hardware caches may already serve repeated loads. The measured ratios describe reuse opportunity. A speedup requires fused GPU A/B timing.

**Correctness. Preserve distinct contacts across the two swept passes.** The default output capacity covers one Top-K list per query. Under motion the second pass can append another list. In a controlled upstream-versus-upstream comparison, extra capacity exposed distinct contacts even after removing duplicates within each frame. For the 25-frame 32K fold ramp to (+64, −64, +32), the default buffer omitted 12.0% of distinct vertex–triangle and 10.1% of distinct edge–edge pair-frames on both Macs. The static +64 control lost zero. These are unique emitted pairs relative to the uncapped upstream detector. Their contribution to independent oracle Top-4 recall still needs measurement. A next experiment can merge or deduplicate the two per-query lists before reserving output and keep caller-specified hard limits explicit.

The same upstream-only experiment at smaller displacements gave the following per-frame union losses, aggregated across the 25-frame fold. The displacement column is the total x change over 24 intervals. The other axes follow (x, −x, x/2).

| Total x displacement | M4 Pro VT / EE loss | M6 VT / EE loss |
|---:|---:|---:|
| 0.03125 | 0.00% / 0.00% | 0.00% / 0.00% |
| 0.0625 | 11.78% / 9.44% | 11.78% / 9.44% |
| 0.125 | 11.80% / 9.51% | 11.80% / 9.51% |
| 0.25 | 11.76% / 9.52% | 11.76% / 9.52% |
| 1 | 11.87% / 9.74% | 11.87% / 9.74% |

## Recent PRs reviewed

The builder already skips repeated centroid partitions, the per-frame query already hoists edge-adjacency loads, and translated traversal already has high-precision internal boxes. Those changes made the remaining edge-leaf work worth measuring. [Builder PR #29](https://github.com/LuckyIYI/fast-collision-detection/pull/29) · [Edge query PR #30](https://github.com/LuckyIYI/fast-collision-detection/pull/30) · [Translated BVH8 PR #33](https://github.com/LuckyIYI/fast-collision-detection/pull/33)

The sleeve and crease changes affect ST-kNN discovery. The atomic update is on CUDA, and the two Swift changes reduce setup and readback. PR #40 changes ST-kNN edge distance far from the origin. The open Metal PR #20 explores traversal layout and temporal warm starts. Its CUDA counterpart #28 has merged. The current contribution targets Metal edge bounds and subtree ownership. [#35](https://github.com/LuckyIYI/fast-collision-detection/pull/35) · [#36](https://github.com/LuckyIYI/fast-collision-detection/pull/36) · [#37](https://github.com/LuckyIYI/fast-collision-detection/pull/37) · [#38](https://github.com/LuckyIYI/fast-collision-detection/pull/38) · [#39](https://github.com/LuckyIYI/fast-collision-detection/pull/39) · [#40](https://github.com/LuckyIYI/fast-collision-detection/pull/40) · [#20](https://github.com/LuckyIYI/fast-collision-detection/pull/20) · [#28](https://github.com/LuckyIYI/fast-collision-detection/pull/28)
