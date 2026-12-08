# ST-kNN edge discovery on irregular meshes

On the 12K Irregular Sleeve, ST-kNN used to pull the same two retained edges from each neighboring edge every frame. Its crease test also read the six-entry propagation stencil, which can omit direct mesh neighbors and include long-range jump links. A locally connected edge could occupy one of the four slots that should go to a nearby contact.

When any vertex has more than six direct neighbors, the edge query now uses the existing eight-entry direct-neighbor table for the crease test. It still probes two retained edges per neighbor. It keeps the closest and rotates the second probe among the remaining slots, falling back to the runner-up on sparse lists. It also rotates the four expansion probes around the closest edge. The mesh records the selection while building topology. This adds no GPU buffer, dispatch or per-frame topology scan. Both backends implement the same selection.

**Research and implementation by Numan Thabit (@Numi2).**

The tested production change is [d39585a3f4](https://github.com/Numi2/fast-collision-detection/commit/d39585a3f4c2094f876105063855915322047308). The benchmark code is from `eb2c132`. The intervening changes on `main` through `7947feef33` touch documentation only.

| GPU | Scene | Hash stride | Edge Top-4 | Critical edge recall | GPU time change |
|---|---|---:|---:|---:|---:|
| M6 | 12K Irregular Sleeve | 2 | 84.40% → 91.80% | 94.49% → 96.67% | -2.47% |
| M6 | 12K Irregular Sleeve | 1 | 85.08% → 92.29% | 94.66% → 96.75% | -1.40% |
| M6 | 10K Unstructured Fold | 2 | 91.60% → 94.72% | 97.36% → 97.92% | -2.35% |
| M6 | 10K Unstructured Fold | 1 | 91.60% → 94.76% | 97.12% → 97.72% | -1.87% |
| M6 | Coarse-on-Fine Contact | 2 | 92.18% → 95.33% | 95.09% → 95.34% | -3.96% |
| M6 | Coarse-on-Fine Contact | 1 | 92.49% → 95.63% | 95.04% → 95.30% | -3.09% |
| M4 Pro | 12K Irregular Sleeve | 2 | 84.41% → 91.82% | 94.53% → 96.72% | -2.88% |
| M4 Pro | 12K Irregular Sleeve | 1 | 85.08% → 92.33% | 94.67% → 96.82% | -2.22% |
| M4 Pro | 10K Unstructured Fold | 2 | 91.50% → 94.65% | 97.12% → 97.80% | -3.29% |
| M4 Pro | 10K Unstructured Fold | 1 | 91.52% → 94.69% | 96.96% → 97.60% | -2.34% |
| M4 Pro | Coarse-on-Fine Contact | 2 | 92.11% → 95.30% | 94.98% → 95.34% | -4.73% |
| M4 Pro | Coarse-on-Fine Contact | 1 | 92.44% → 95.63% | 95.02% → 95.39% | -3.46% |

Recall values are medians over seven candidate and fourteen baseline trajectories, using the frozen CPU oracle, cutoff ties and the benchmark’s three-substep window. GPU change is the median of 120 paired ratios of mean GPU time per frame. The engines alternated execution order, with one warm-up trajectory and the first five frames of each timed trajectory excluded. Timing covers the entire ST-kNN detection call on the GPU.

The 10K Unstructured Fold and Coarse-on-Fine Contact also gained 3.1–3.2 percentage points of edge Top-4 recall at both hash strides. All three affected scenes improved critical-edge recall and paired GPU time on both Macs. The other nine have no vertex above degree six and use the original buffer and kernel. Baseline and candidate Metal libraries for that path were byte-identical when built with the same input filename (SHA-256 `5178e829d8bc0c320388102bbe701042ba8ceec851b3bca8b49a64c9bf5d7c9c`). Individual replays still vary because threads compete to write reverse hints.

Across all 12 scenes, both hash strides and both GPUs, the full scorer reported zero invalid pairs. The highest observed ST-kNN bloat across the repeated quality runs was below 0.685×, against the suite limit of 2.5×. Sleeve bloat rose slightly, from roughly 0.0936× to 0.0941× at stride 2.

A separate instrumented stride-2 run logged each canonical edge candidate before ranking. On M4 Pro, oracle Top-4 slots reached by a proposal rose from 88.12% to 91.80%, and slots recovered in the output rose from 84.22% to 91.69%. M6 moved from 88.31% to 91.91% proposed and 84.39% to 91.80% recovered. Each emitted pair was checked against the proposal log.

Apple M4 Pro (16 GPU cores) ran the production Swift package and runtime-compiled Metal via `bash scripts/score.sh`. Apple M6 (12 GPU cores) ran the same frozen suite and both ST-kNN Metal binaries; its system volume lacked space for the runtime Metal compiler cache, so the M6 measurements used precompiled Metal libraries. The two GPUs also ran interleaved baseline/candidate timing at each hash stride. An initial unpaired M6 scoreboard showed slower suite totals under shared load. Two full-suite paired timing blocks (64 and 84 trajectories, opposite starting order) reduced the sum of per-scene GPU times at each stride. M6 improved by 0.86–1.80% and M4 Pro by 0.66–1.20%. For each paired trajectory we summed the mean GPU milliseconds of the twelve scenes, then took the median relative change across trajectories.

The release Swift build, collapsed-triangle C fixture and Python edge Top-K regression passed. Clang compiled both CUDA EE specializations to `sm_80` PTX and built host objects for the kernel and launcher. CUDA hardware validation is open.

## Reproduce on an Apple GPU

Use a checkout containing the baseline revision and an unused destination directory. The driver creates copies of the benchmark and instruments only those copies. The ordinary-mesh byte comparison is checked during the build. Metal 3.0, Swift and Python 3 are required.

```sh
python3 repro/build.py /path/to/fast-collision-detection /tmp/stknn-run
cd /tmp/stknn-run/bin
VARIANTS=base,gated,base REPS=7 ./lab quality.json
MODE=time VARIANTS=base,gated REPS=64 ./lab suite-time.json
MODE=time VARIANTS=gated,base REPS=120 SCENE=Sleeve ./lab sleeve-time.json
VARIANT=base ./trace trace-before.json
VARIANT=gated ./trace trace-after.json
VARIANT=base ./score --json score-before.json
VARIANT=gated ./score --json score-after.json
```

Run `python3 repro/summarize.py` from the evidence checkout to print the tables. The `raw/` directory contains individual GPU frame timings in milliseconds, quality scores, independent scoreboards and proposal counts. Timing files group frames by trajectory. The quality score array contains VT critical, EE critical, VT Top-4, EE Top-4 (percentages), and pair bloat (ratio), in that order. Quality runs interleave two independent baseline engines and one candidate; each `rep` has two baseline rows and one candidate row per scene and stride. A proposal trace is diagnostic and does not time the shipping kernel.

The direct-neighbor table holds up to eight IDs per vertex. Higher-degree vertices continue to use that bounded representation. The measurements cover Suite v3. The observed candidate search is approximate.


## Runtime-compiled Metal on M4 Pro

Sequential scoreboard runs can differ with GPU load. In the single native before/after scoreboards, sleeve GPU time increased in both configurations even as suite totals decreased. We therefore compiled the two source shaders through the production Metal runtime in the same process and alternated them on identical frames. The table shows the median paired change over 120 trajectories per cell, independently with and without copying the output pairs to the CPU. The timer is GPU time in both cases.

| Scene | GPU-only, s=2 | GPU-only, s=1 | With pair readback, s=2 | With pair readback, s=1 |
|---|---:|---:|---:|---:|
| Sleeve | -2.69% | -2.44% | -2.75% | -2.04% |
| Unstructured | -3.70% | -2.35% | -2.65% | -2.47% |
| Coarse-on-Fine | -4.94% | -3.53% | -4.87% | -3.61% |

```sh
python3 repro/native.py /path/to/fast-collision-detection /tmp/stknn-native
cd /tmp/stknn-native
BASE_SHADER="$PWD/original.metal" READBACK=1 VARIANTS=base,gated REPS=120 SCENE=Sleeve MODE=time .build/release/fcd-bench native.json
```
