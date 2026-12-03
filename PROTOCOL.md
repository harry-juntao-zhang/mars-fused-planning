# Q1 protocol (pre-registered before the main experiment)

Version 1.0, written 2026-11-29, before any main-experiment results were seen. A 3-crop pilot was used only to check that the code runs, to time it, and to see what Mars terrain looks like (see "Pilot" below). Any later change to this file is recorded in the change log at the bottom, with its reason.

## Question

An energy-aware rover replans as its onboard sensor reveals terrain. How much extra energy and distance does it spend because its prior elevation map is coarse, and how does that depend on:

- (a) the prior map's resolution,
- (b) the onboard sensing range,
- (c) how rugged the terrain is?

Is there a prior resolution beyond which further refinement buys little?

Related work: Urmson (2005) studied the prior-map-resolution × sensing-horizon trade-off for path cost on terrestrial and fractal terrain. This study extends the question to:

- an energy objective with a hard slope limit,
- real Mars terrain (HiRISE DTMs),
- an explicit dependence on terrain ruggedness.

## Hypotheses (stated before the main run)

- **H1.** Extra energy (relative to a robot that knows the true terrain) does not decrease as the prior cell size grows; it increases overall. Tested with a monotone trend test across prior levels.
- **H2.** The effect of prior resolution grows with terrain ruggedness. Tested as the interaction between prior coarseness and ruggedness.
- **H3.** Over the ranges studied, improving the prior from none to 20 m reduces extra energy more than increasing the sensing range from 20 m to 60 m.
- **E1 (exploratory, no hypothesis).** Where does the curve of extra energy against prior cell size flatten? Report it; do not claim a "threshold" unless a pre-set rule identifies one: the smallest prior cell size at which median extra energy is within 2 percentage points of the 8 m prior.

## Terrain sample

- **Source.** All 1 m equirectangular HiRISE DTMs (DTEEC*) on hirise-pds.lpl.arizona.edu. There are 891 candidates (`data/hirise_dtm_catalog.csv`).
- **Random set (unbiased Mars sample).** Products are drawn without replacement with seed 2026. From each product, one random 1200 m × 1200 m window with no missing data is taken and block-averaged to 4 m cells (300 × 300 grid). Target: 150 crops.
- **Ruggedness.** For each crop, the 90th percentile of slope (degrees) on the 4 m grid, computed before any planning.
- **Analysis strata, fixed now.**
  - Benign: p90 slope < 8°.
  - Moderate: 8–15°.
  - Rugged: ≥ 15°.

  If a stratum has fewer than 20 crops, more random crops are drawn, keeping only those that land in the under-filled stratum. The draws continue in the same seeded order, and this is reported. At most 20 crops per stratum enter the main analysis, taken in sampling order.
- **Start/goal pairs.** 10 per crop.
  - Endpoints are uniform on cells with local slope < 10°.
  - Straight-line distance is 400–800 m.
  - A pair is kept only if a drivable route exists on the true terrain.
  - The rejection rate is reported.
  - Seeded per crop by product name.

## Robot and physics (fixed)

| Parameter | Value |
|---|---|
| Mass | 1025 kg |
| Gravity | Mars, g = 3.71 m/s² |
| Rolling resistance Crr | 0.10 |
| Drivetrain efficiency η | 0.6 |
| Maximum slope | 20° |

- **Edge energy.** E = max(0, m g (Crr d + Δz)) / η. Downhill moves cost 0 (no regeneration).
- **Forbidden moves.** Any move with |Δz/d| > tan 20°.
- **Mass and η.** These scale all energies equally, so they cannot change routes. They affect only absolute kJ.

## Conditions

- **Prior DEM.** The truth is block-averaged to cell size c, then bilinearly upsampled. Levels:
  - c = 8 m
  - 20 m (≈ CTX DTM)
  - 40 m
  - 100 m
  - 200 m
  - no prior (flat)
- **Sensing radius R.** 20, 40 or 60 m. A disk around the rover is revealed perfectly after every step.
- **Belief.** An edge uses the true Δz once both of its cells have been sensed, and the prior Δz otherwise.
- **Planning.** Exact minimum-energy path on the belief graph (Dijkstra).
- **Replanning.** Triggered when the remaining path crosses an edge known to be too steep.
- **Oracle.** Knows the true terrain and plans once. This is the reference for every pair.

## Outcomes

- **Primary.** Extra energy = E_driven / E_oracle − 1.
- **Secondary.**
  - Extra distance
  - Number of replans
  - Success, defined as reaching the goal within 2000 replans
- **Unit of analysis.** The crop. Pair-level outcomes are averaged within each crop first, to avoid pseudo-replication.
- **Ratio caveat.** Ratios are unstable when oracle energy is near zero (mostly downhill trips). Pairs with oracle energy below the 5th percentile of all oracle energies are excluded from ratio outcomes and reported separately as absolute kJ. This rule is fixed now.

## Statistics

- **Medians and CIs.** Per-condition median of crop-level extra energy, with 95% bootstrap CIs (10,000 resamples of crops).
- **H1.** Within each stratum and R, a Page's trend test across the six ordered prior levels (crops as blocks).
- **H2.** The Spearman correlation between crop p90 slope and the crop's extra energy gap, defined as (no prior − 8 m prior) at R = 40 m, with a 95% bootstrap CI.
- **H3.** A paired Wilcoxon signed-rank test across crops at the rugged and moderate strata:
  - effect A = extra(no prior, R = 20) − extra(20 m prior, R = 20)
  - effect B = extra(no prior, R = 20) − extra(no prior, R = 60)
  - test whether A > B
- **Multiple comparisons.** The family is the three hypothesis tests. Holm correction, α = 0.05.
- **Effect sizes.** Report effect sizes and CIs, not only p-values.

## Sensitivity (secondary, reported in full whatever the outcome)

- Crr ∈ {0.05, 0.2}
- Maximum slope 30°
- A noisy prior: Gaussian noise σ = 0.5 m and 2 m added to the coarse DEM before upsampling

## Known limitations (stated in advance)

- The prior is a smoothed version of the truth, so it has no independent orbital DEM errors. The noisy-prior sensitivity run only partly addresses this.
- Sensing is perfect inside R and absent beyond it.
- The planning grid is 4 m, so features smaller than 4 m are averaged out.
- Rolling resistance is uniform; there are no terrain classes on Mars in this study.
- Replanning is from scratch, not incremental (D* Lite). This affects compute time, not paths.

## Pilot (3 random crops, 3 pairs each; not used for hypothesis tests)

- Terrain was benign: median slope 2–6°, and fewer than 0.5% of cells steeper than 20°.
- In the two flattest crops, extra energy was 0–4% for every prior level.
- In the most rugged crop (p90 slope 11°), the flat prior cost up to 24% extra energy.
- Run time is about 0.07 s per run without replanning, and up to 0.3 s with replanning.
- This is why terrain ruggedness was added as a stratification variable.

## Change log

- v1.0, 2026-11-29: initial version.
- v1.1, 2026-11-29: the first main run stopped because one rugged crop had no cells flatter than 10°, so no valid start/goal pair existed. No outcomes had been computed. New rule: a crop that yields fewer than 5 valid pairs is excluded and replaced by the next unused crop of the same stratum, in sampling order. Exclusions are listed in `results/main_pairs_meta.csv`. This rule may select against the most extreme terrain; that is reported as a limitation. Also, the sampler drew 160 crops instead of the 150 target, because it runs in parallel batches. Selection still takes the first 20 per stratum in sampling order.

---

# Addendum v1.2 (2026-11-29): H4, a confirmatory test on held-out crops

## Why this addendum exists

After the main analysis, an exploratory run (`results/explore_replan.md`) compared two replanning rules:

- the pre-registered steepness-only rule;
- replanning every 5 steps (20 m) on all sensed information.

With no elevation prior and frequent replanning, rovers on rugged terrain sometimes wandered for kilometres. The worst trip drove 14 km for a 480 m trip, using 20× the oracle energy. Trajectory inspection traced this to an optimistic flat prior combined with the gravity term: a known climb can look more expensive than a long detour into unknown, assumed-flat ground.

This finding came from looking at the data, so it is not evidence yet. It is stated here as H4 and tested only on crops that played no part in the main analysis or in the exploratory run.

## Held-out sample

- **Crops.** Crops from the 160 sampled that were not analysed in the main run (not selected and not excluded), in the moderate and rugged strata.
- **Selection.** The first 20 per stratum in sampling order, with the same replacement rule (fewer than 5 valid pairs → next crop).
- **Pairs.** 5 per crop, generated exactly as in the main protocol.

## Conditions

- **Prior:** none, or 20 m.
- **Sensing radius R:** 20 or 60 m.
- **Replanning:**
  - steepness-only (as in the main protocol);
  - every 5 steps (20 m), using all sensed information, as well as the steepness trigger.
- **Cap:** 2000 replans per trip. A trip that reaches the cap counts as a failure.

## Outcomes

- **Extra energy.** As in the main protocol, with the same oracle-energy exclusion threshold, 133.5 kJ, carried over from the main run.
- **Thrash.** A trip whose driven distance is more than twice the oracle distance, or that fails. Thrash is defined on distance, so no trips are excluded from this outcome.

## Hypotheses

Both tests use crops as the unit, pool the moderate and rugged strata, and use R = 20 m.

- **H4a.** With no prior, replanning every 20 m gives higher crop-level extra energy than steepness-only replanning. Test: one-sided paired Wilcoxon signed-rank.
- **H4b.** With replanning every 20 m, the crop-level thrash rate is lower with the 20 m prior than with no prior. Test: one-sided paired Wilcoxon signed-rank on per-crop thrash proportions.

The family is H4a and H4b, with Holm correction at α = 0.05.

## Reported regardless of outcome

- All cells (prior × R × replanning) for both strata, with bootstrap CIs.
- Thrash rates, and the distribution of driven/oracle distance.

## Exploratory only (no hypothesis attached)

- R = 60 m.

---

# Addendum v1.3 (2026-11-30): H5, how the coarse prior is compressed

Written before any H5 code was run on any crop. A code check on two crops from the main run is allowed. It reports only run time and whether trips finish, and it is listed in the change log.

## Why this addendum exists

Urmson (2005, ch. 3 and 5) built coarse priors by averaging a slope-derived traversal cost within each coarse cell. He found that averaged ("nominal") priors beat optimistic (cell minimum) and pessimistic (cell maximum) priors.

Our main protocol instead averages elevation, then computes slope and energy from the smoothed surface. Smoothing removes slope, so an elevation-averaged prior may be systematically optimistic about climbing energy and steepness. That could explain some of the long detours seen in H4.

Averaging cost has its own failure modes:

- it mixes travel directions;
- it can hide a narrow passable corridor;
- impassable edges have no finite cost to average.

So the outcome is not obvious. H5 tests it.

## Prior constructions

All priors use the same coarse cell size c ∈ {20 m, 40 m}, that is k = 5 or 10 grid cells per side. Every prior stores a fixed amount of information per coarse cell.

- **E (elevation average).** As in the main protocol: block-mean elevation, bilinear upsampling, then edge energy and feasibility from the upsampled DEM.
- **K (cost average, direction-aware).** Separately for each of the 8 move directions, using the true 4 m terrain:
  - Each block gets its fraction of feasible edges, f_ok.
  - It also gets the mean true edge energy over its feasible edges.
  - Every edge whose source cell lies in the block receives the block values, piecewise constant.
  - A prior edge is feasible if f_ok ≥ 0.5, fixed now. Its prior energy is the block mean feasible energy.
  - A block with no feasible edges in that direction is infeasible in that direction.
- **EK (hybrid, mechanism only).** Energy from E, feasibility from K.
- **KE (hybrid, mechanism only).** Energy from K, feasibility from E.
- **none.** Flat prior, as in the main protocol.

## Sample (held out)

- **New crops.** Crops are drawn by continuing the same seeded sampling order (seed 2026, `terrain.py`).
- **Eligible crops.** Only crops never used in the pilot, the main run, the sensitivity runs, the exploratory replanning run, or H4. Crops that were already sampled but never used are eligible.
- **Selection.** Moderate and rugged strata only. The first 20 eligible crops per stratum, in sampling order.
- **Replacement.** Same rule as before: fewer than 5 valid pairs → next crop.
- **Pairs.** 5 pairs per crop, generated exactly as in the main protocol.

## Conditions

- **Prior:** none, or E, K, EK, KE at c = 20 and 40 m.
- **Sensing radius R:** 20 and 40 m.
- **Replanning.** Every 5 steps (20 m) plus the steepness trigger. This is now the primary rule, matching Urmson's per-step sense–plan cycle more closely than the steepness-only rule.
- **Secondary condition.** Steepness-only replanning for E and K at both c, with R = 20 m.
- **Fixed settings.** Physics as in the main protocol: Crr 0.10, 20° limit. Cap of 2000 replans.

## Outcomes

- **Extra energy.** E_driven / E_oracle − 1, for successful trips with oracle energy ≥ 133.5 kJ (threshold carried over from the main run).
- **Thrash.** Failure, or driven distance > 2 × oracle distance.
- **Success rate.** Reported for every cell.
- **Unit of analysis.** Crop-level means.

## Hypotheses (primary condition: R = 20 m, replanning every 20 m, moderate and rugged pooled)

Expected direction: K better than E. The tests are two-sided, because cost averaging can also hurt.

- **H5a.** Crop-level extra energy differs between K and E at c = 40 m.
- **H5b.** Crop-level extra energy differs between K and E at c = 20 m.
- **H5c.** Crop-level thrash rate differs between K and E at c = 40 m.

All three use a paired Wilcoxon signed-rank test across crops, with zsplit for zero differences in H5c. The family is H5a–c, with Holm correction at α = 0.05.

Effect sizes are reported as the median paired difference, with 95% bootstrap CIs (10,000 resamples of crops).

## Exploratory, no hypothesis

- The 2×2 decomposition (E, EK, KE, K): does any K advantage come from knowing feasibility or from knowing energy?
- R = 40 m.
- Steepness-only replanning.
- Strata analysed separately.

## Known limitations of H5

- The K prior is computed from the true 4 m terrain. In practice a coarse cost summary would be derived from an orbital DTM, which is itself noisy, so H5 measures the value of the compression scheme, not of any real data product.
- The 0.5 feasibility threshold is a design choice and is not varied.

## v1.3 change log

- 2026-11-30, crop sampling: the seeded sampler (`terrain.py --n 230`) was extended from 160 to 240 crops. The extra 80 come from continuing the same seeded order; batching overshoots the target, so 240 rather than 230 were drawn. Eligible held-out crops: 44 moderate, 41 rugged. Eligibility is decided by stratum only; no planning was run on these crops before H5.
- 2026-11-30, code check: `h5.py --check 2` was run on two rugged crops from the main run (not held out). It printed only trip counts, completion, and run time: 110 trips each, all finished, 150–280 s per crop on 1 core. No outcome values were viewed.
- 2026-11-30, K-prior unit test: with 1-cell blocks, K reproduces the true feasibility and energy exactly.

## H5 outcome (recorded 2026-11-30, after the run; nothing above was changed)

- **Sample.** 40 crops (3 excluded and replaced), 4400 trips. Every trip with a prior succeeded.
- **H5a (c = 40 m).** K − E median +0.6 pts, 95% CI [−0.3, 1.5], Holm p = 0.54. No difference.
- **H5b (c = 20 m).** K − E median +1.5 pts, CI [0.8, 2.1], Holm p = 0.0002. K is worse. The predicted direction (K better) was wrong.
- **H5c.** Thrash was 0 for all priors, so there is no difference. Thrash occurs only with no prior.
- **Exploratory 2×2.** EK equals E, and KE is close to K, so the deficit of K comes from its energy information, not its feasibility information.

---

# Addendum v1.4 (2026-11-30): H6, how realistic prior-DEM error changes the value of resolution

Written before any H6 code was run.

## Why this addendum exists

In the noise2 sensitivity run (σ = 2 m, independent at the prior's own cell scale), the 8 m prior became worse than coarser priors, and in benign and moderate terrain worse than no prior. Two things motivate this follow-up:

- **Observed error structure.** USGS documentation for HiRISE and CTX DTMs describes three error components:
  - short-wavelength "pebbling", with amplitude near the expected precision;
  - medium-wavelength jitter "washboard";
  - long-wavelength tilt.

  The same documentation notes that a 3 m error makes a 9° slope over 20 m, but less than 1° over 200 m.
- **Precision scales with post spacing.** CTX: 20 m posts, expected precision about 3–5 m. HiRISE: 1–2 m posts, precision from tens of cm to about 3 m depending on the source.

H6 asks whether "finer is better" (H1) survives under error structures like these.

## Error models (added to the elevation-average prior E only)

| Model | What is added | Parameters |
|---|---|---|
| **M0** | Nothing (clean) | — |
| **M1, pebble** | Independent Gaussian error per prior cell, bilinearly upsampled. Same as the earlier noise runs. | σ = 2 m |
| **M2, long-wave** | A smooth Gaussian random field added to the true DEM before block averaging. White noise on the 4 m grid, Gaussian-filtered with a kernel std of 100 m, then rescaled to the target σ. | σ = 2 m |
| **M3, product-scaled pebble** | As M1, but σ scales with cell size. | σ = 0.15·c: 1.2, 3, 6 and 15 m for c = 8, 20, 40 and 100 m. The ratio 0.15 is the low end of the CTX ratio (3–5 m over 20 m). |

Random seeds are deterministic: zlib.crc32 of (product, model, c).

The earlier noise runs seeded with Python's `hash()`, which is randomized per process. Their noise draws are therefore not exactly reproducible. This is recorded as a limitation of the noise05 and noise2 runs.

## Sample (held out)

- **Strata.** Benign, moderate and rugged: 20 crops each.
- **Eligible crops.** Crops never used before (pilot, main, sensitivity, exploratory, H4, H5), taken in seeded sampling order. The sampler is extended to 320 crops if needed.
- **Replacement.** Same rule as before.
- **Pairs.** 5 per crop.

## Conditions

- **Priors:** E at c ∈ {8, 20, 40, 100} m under M0–M3, plus no prior.
- **Sensing radius:** R = 20 m.
- **Replanning:** every 20 m (primary) and steepness-only (secondary).
- **Physics:** as in the main protocol.

## Outcomes

As in H5: extra energy (successful trips with oracle energy ≥ 133.5 kJ), thrash, and success. Crop-level means.

## Hypotheses (primary: replanning every 20 m, all 60 crops pooled; crop is the unit)

- **H6a (replicates noise2).** Under M1, extra energy differs between c = 8 and c = 40. Expected: 8 m is worse. Two-sided paired Wilcoxon.
- **H6b.** Under M2, extra energy differs between c = 8 and c = 40. Expected: 8 m is better or equal, because long-wave error adds little local slope. Two-sided paired Wilcoxon.
- **H6c.** Under M3, extra energy increases with c across 8, 20, 40 and 100 m. Page trend test, crops as blocks.

The family is H6a–c, with Holm correction at α = 0.05.

## Exploratory

- Strata analysed separately.
- The best c under each error model.
- Steepness-only replanning.
- Thrash and success.

## Changes to how the job runs (no effect on results)

- Crops from all strata are queued together.
- Each crop is saved as soon as it finishes, so an interrupted run resumes where it stopped.
- The worker count is raised to 20.
- Pair validity and replacement are decided in a pre-pass before any trips run, so the selected crops do not depend on worker count or completion order.

## v1.4 change log

- 2026-11-30, crop sampling: the sampler was extended to 320 crops; batching overshoots the target, so 335 were drawn. Eligible crops for H6: 69 benign, 58 moderate, 64 rugged. No planning was run on them.
- 2026-11-30, code check: `h6.py --check 1` on one main-run rugged crop. Only trip count, completion and run time were printed: 170 trips, all finished, 148 s on 1 core.
- 2026-11-30, error-model unit check on the pilot crop: σ for M1 and M3 is the error at the prior's posts; bilinear interpolation lowers the realised std between posts (M1: about 1.3 m). Median spurious slope:
  - M1: 12.9° at c = 8, 3.6° at c = 40.
  - M2: about 1° at both.
  - M3: 8–10° at all c.

## H6 outcome (recorded 2026-11-30, after the run; nothing above was changed)

- **Sample.** 60 crops (none excluded), 10,200 trips.
- **H6a, confirmed.** Under M1 (pebble, 2 m), c8 − c40 median +2.8 pts, CI [1.9, 4.3], Holm p = 1e-7. 8 m is worse in 83% of crops.
- **H6b, confirmed.** Under M2 (long-wave, 2 m), c8 − c40 median −2.4 pts, CI [−3.2, −1.8], Holm p = 4e-11. 8 m is better in 97% of crops.
- **H6c, confirmed.** Under M3 (σ = 0.15c), extra energy rises with c. Medians are 9.6, 20.1, 30.8 and 47.3% for c = 8, 20, 40 and 100 m; Holm p = 3e-38.
- **Exploratory.**
  - Under M3, priors coarser than 8 m are worse than no prior in benign terrain at every c, in moderate terrain at c ≥ 40 m, and in rugged terrain at c = 100 m.
  - Without a prior, rugged thrash is 30% and moderate thrash is 8%.

---

# Addendum v1.5 (2026-11-30): H7 (map-fusion consistency) and a re-run of H1–H3 and H6 with a corrected planner

Written after an exploratory analysis (`results/explore_h7.md`, 12 already-used crops) and before any of the runs below.

## Why this addendum exists

The planner's belief took each edge's Δz from the truth when both ends were sensed and from the prior otherwise ("mixed" belief). Elevation is then not path-independent:

- descending inside the sensed area is free;
- the regained altitude is never charged, because the rest of the route uses prior elevations.

In the exploratory runs, fusing sensed truth and prior into one consistent elevation map ("fused" belief) had three effects:

- thrash was removed;
- extra energy fell sharply;
- the effect of replanning frequency reversed, becoming consistent with Dean (2013).

**The fused belief** (fixed now): true z on sensed cells; elsewhere, prior z plus a correction field. The correction field is a normalized Gaussian average (σ = 40 m) of (true − prior) over sensed cells, falling back to the global mean far from sensed cells. Energy is computed from this one map. Feasibility is as before: true on edges whose two ends are sensed, prior otherwise.

**Effect on earlier results.**

- The H4 thrash results and the "periodic replanning costs more" observations were obtained with the mixed belief. They are now considered at least partly artefacts of that belief.
- H1–H3, H5 and H6 also used the mixed belief.

## Part A: H7, confirmatory on new held-out crops

- **Sample.** 20 crops per stratum (benign, moderate, rugged), in seeded sampling order, never used before (pilot, main, sensitivity, H4, H5, H6). Same replacement rule. 5 pairs per crop.
- **Conditions.** All combinations of:
  - prior: none, E8, E40, or E40 with M1 error (2 m pebble);
  - belief: mixed or fused;
  - replanning: steepness-only, every 5 steps, or every step.

  R = 20 m. Physics as in the main protocol.
- **Hypotheses.** Primary condition: all 60 crops pooled, replanning every step. Tests are two-sided paired Wilcoxon across crops; zsplit is used for proportions.
  - **H7a.** With no prior, the thrash rate differs between fused and mixed. Expected: fused lower.
  - **H7b.** With E40, extra energy differs between fused and mixed. Expected: fused lower.
  - **H7c.** Under the fused belief with E40, extra energy differs between replanning every step and steepness-only. Expected: every step lower, as in Dean (2013).

  The family is H7a–c, with Holm correction at α = 0.05.
- **Exploratory.** All other cells, and strata analysed separately.

## Part B: re-run of earlier confirmatory tests with the corrected planner (fused belief, replanning every step)

- **Main protocol (H1, H2, H3, E1).** Same 60 crops, same 10 pairs per crop, all priors and all R. Tag `fused`, analysed with the unchanged `analyze_q1.py`. The same tests and Holm family are reported whatever the outcome.
  - These crops are not held out: they were used for the original tests.
  - The re-run tests whether the conclusions survive the planner correction. It is not a new independent confirmation.
- **H6.** Same 60 crops, same pairs, error models M0–M3 at c ∈ {8, 20, 40, 100}, plus no prior. The same H6a–c tests are applied.
- **H5 is not re-run.** The K prior stores energies, not elevations, so it cannot be fused into a consistent elevation map. Whether cost-type priors can be used consistently is left as an open question and is stated as a limitation.

## Run notes

- Workers: up to 28 processes, one math thread each.
- Each crop is saved as soon as it finishes, and an interrupted run resumes.
- Pair validity is decided in a pre-pass.
## v1.5 change log

- 2026-11-30, code check: `q1v2.py check` on one main-run rugged crop. Only trip counts, completion and run time were printed (1 core):
  - h7: 120 trips, all finished, 446 s.
  - main: 180 trips, all finished, 1716 s.
  - h6: stopped after more than 10 minutes to save time; not checked.

  No outcome values were viewed.
- The cloud copies of `results/h6_crops.csv` and `h6_pairs_meta.csv` were re-created from the laptop originals; the content is identical.

## v1.5 outcomes (recorded 2026-12-01, after the runs; nothing above was changed)

- **H7** (60 held-out crops, 7200 trips): all confirmed.
  - **H7a.** Thrash with no prior, replanning every step: fused 5.3% vs mixed 14.3%; Holm p = 0.002.
  - **H7b.** E40, every step: fused − mixed median −2.7 pts, CI [−3.6, −2.1]; Holm p = 5e-11.
  - **H7c.** Fused E40: every step − steep-only median −1.1 pts, CI [−2.0, −0.7]; Holm p = 1e-8.
- **Main re-run** (fused belief, every step; 60 crops, 10,800 trips; same tests).
  - **H1** holds: rugged R40 Page p = 1e-19.
  - **H2** holds: ρ = 0.84, CI [0.73, 0.92].
  - **H3** holds but is much weaker: median A 7.4 vs B 5.6 pts; CI of A − B [−0.02, 3.0] pts; p = 0.0006. Sensing range now matters.
  - **E1** levels move to 200 m (moderate) and 100 m (rugged).
  - **Rugged R40:** 8 m → none = 0.6% → 10.6% (mixed/steep-only: 2.2% → 26.5%).
- **H6 re-run** (fused belief, every step; 60 crops, 5100 trips).
  - **H6a NOT confirmed:** c8 − c40 under M1 median +0.04 pts, CI [−0.35, 0.43]; Holm p = 0.95.
  - **H6b holds:** −0.6 pts, CI [−1.2, −0.3].
  - **H6c holds:** medians 1.5, 4.1, 8.3 and 15.1%.
  - **Exploratory.** Under M3, priors are worse than no prior in benign terrain (all c, none 0.5%), in moderate terrain at c ≥ 40 m (none 7.2%), and in rugged terrain at c = 100 m (none 15.3%).

---

# Addendum v1.6 (2026-12-01): robustness checks for the workshop paper (no new hypotheses)

Written before the runs. These checks use the H7 crops: 60 crops, 5 pairs each, R = 20 m. These crops were already used for H7, so the checks test robustness only. Every result is reported whatever the outcome.

## S1: fusion smoothing scale

- **Settings.** Fused belief, replanning every step, priors none, E40 and E40+M1.
- **σ values.** 10, 20, 80 and 160 m, plus "global offset only" (a single mean correction). σ = 40 m comes from `h7_runs.csv`.
- **Reported.** Median paired difference from σ = 40 m, with bootstrap CI.

## S2: rolling resistance

- **Values.** Crr ∈ {0.06, 0.20}. In the literature, about 0.06 for Mars and about 0.1 for volcanic terrain; COBRA's granular simulation uses 0.05. Our 0.10 sits inside this range.
- **Settings.** Priors none and E40; mixed and fused belief; replanning every step and steepness-only.
- **Reported.** H7a/b/c-style comparisons at each Crr: Wilcoxon p and median difference, with no Holm family, because these are robustness checks.
- **Ratio exclusion.** The 5th percentile of oracle energy within each Crr level, which is the main-protocol rule.

## Not changed

Physics and sensing otherwise as in v1.5. Code: `sens_v16.py`; `fused.py` gained an optional `sigma_m` argument whose default (40 m) is unchanged.

## v1.6 outcomes (recorded 2026-12-02, after the runs)

- **S1, fusion scale** (paired differences from σ = 40 m, fused belief, every step).
  - **No prior:** σ = 10 m gives −0.8 pts, CI [−2.3, −0.2]; 20 m gives −0.5; 80 m +0.6; 160 m +1.2; global offset only +1.4, CI [1.0, 2.7].
  - **E40:** all within ±0.07 pts.
  - **E40 + M1:** −0.9 (10 m) to +0.4 (160 m).
  - **Conclusion.** Smaller σ (more local correction) is better. Even the global offset only (no prior 4.9%) stays far below the mixed belief (12.5% in H7).
- **S2, rolling resistance.**
  - **Crr = 0.06:** fused − mixed (E40, every step) −5.5 pts, CI [−8.0, −3.5]; every step − steep-only (fused E40) −4.9, CI [−8.3, −3.4]; thrash with no prior −12 pts, p = 0.002.
  - **Crr = 0.20:** −0.6, CI [−0.9, −0.3]; −0.07, CI [−0.16, −0.01]; thrash −2.7 pts, p = 0.16 (not significant).
  - **Conclusion.** Same direction at both values; the effects grow as Crr falls, because the gravity term then dominates. Crr = 0.10 is therefore intermediate.

---

# Addendum v1.7 (2026-12-02): J1, real orbital priors (CTX) instead of degraded HiRISE

Written before any J1 run. A single-crop prototype was run on one H5 crop only to check reading, reprojection and coverage. It printed only coverage, the vertical offset and the residual std; no planning was run.

## Why

All earlier priors were degraded copies of the true HiRISE grid. J1 instead uses real, independently produced USGS CTX DTMs:

- posting about 20 m;
- produced with ASP;
- aligned to MOLA.

These serve as the prior over the same window, with the HiRISE 1 m DTEEC (block-averaged to 4 m) as truth. A real product carries its own resolution loss, stereo noise and registration errors.

## Data

- **Crops.** Crops never used before (pilot, main, sensitivity, H4, H5, H6, H7), in the seeded sampling order. More crops may be sampled with the same seeded sampler if needed.
- **Choice of CTX DTM.** For each crop, STAC (`mro_ctx_controlled_usgs_dtms`) is searched with the crop's footprint. Among items whose DTM covers 100% of the window after reprojection, the first in alphabetical item-id order is used. A crop with no fully covering item is skipped and recorded.
- **Reprojection.** The CTX DTM is reprojected onto the crop's 4 m grid in the HiRISE CRS with bilinear resampling (rasterio). No vertical or horizontal adjustment is applied: the prior is the product as delivered.
- **Recorded per crop.** CTX item id, median vertical offset (CTX − HiRISE) and residual std.
- **Selection.** 20 crops per stratum (benign, moderate, rugged), with the same pair-validity replacement rule; 5 pairs per crop.

## Conditions

- **Priors:**
  - CTX (real);
  - E20: the HiRISE block mean at 20 m, matching CTX posting;
  - E20+M3-like: E20 plus independent per-cell error σ = 3 m (= 0.15 × 20 m);
  - none.
- **Belief:** mixed or fused (σ_fuse = 40 m, unchanged).
- **Replanning:** every step, or steepness-only.
- **Other settings:** R = 20 m; physics as in the main protocol.

## Hypotheses

Crop is the unit; all 60 crops pooled; two-sided paired Wilcoxon; Holm family J1a–c, α = 0.05.

- **J1a.** With the real CTX prior and every-step replanning, extra energy differs between fused and mixed. Expected: fused lower, replicating H7b on real data.
- **J1b.** Fused, every step: extra energy differs between the real CTX prior and no prior. Expected: CTX lower.
- **J1c.** Fused, every step: extra energy differs between the real CTX prior and the clean synthetic E20. Expected: CTX higher, because real error costs energy.

## Exploratory

- Is CTX closer to E20 or to E20+M3-like?
- Strata analysed separately.
- Steepness-only replanning.
- Thrash.
- Relation between per-crop residual std and extra energy.

## v1.7 change log (before any J1 planning run)

- 2026-12-02, data check during preparation: the CTX DTMs as delivered are often shifted horizontally relative to the HiRISE DTMs by 100–1000 m. On 29 prepared crops:
  - the correlation at nominal registration ranged from −0.48 to 0.99;
  - the best-shift correlation ranged from 0.38 to 1.00;
  - shifts were mostly 100–400 m.

  A rover using an orbital map would localize against it (terrain-relative navigation), so the primary CTX prior is now horizontally co-registered:
  - search an integer shift in 20 m steps within ±1 km that maximizes the correlation between CTX and the HiRISE crop block-averaged to 20 m;
  - reproject CTX with that shift;
  - leave the vertical offset untouched (the planner is invariant to it).
- **Exclusion rule.** Crops with best-shift correlation below 0.9 are excluded as unreliably registered and recorded. This favours crops with more relief, which is stated as a limitation.
- **Extra exploratory prior.** The unregistered "as delivered" CTX (CTXraw) is added. J1a–c use the registered CTX.
- Only coverage, correlations, shifts and residual std were inspected; no planning outcome had been computed.
- 2026-12-02, prep fix: some STAC items have no "dtm" asset. This raised an error that wrongly skipped 14 crops; such items are now skipped individually and those crops retried.
- First prep pass yield: 7 benign, 6 moderate and 10 rugged usable crops out of 70 eligible. The seeded sampler is being extended (`terrain.py --n 470`, same seed and order) to reach 20 per stratum.
- 2026-12-02, prep finished: sampler extended to 478 crops (same seed and order); 20 usable crops per stratum.
  - Benign: 20 ok, 24 without full CTX coverage, 29 rejected for registration (r < 0.9).
  - Moderate: 20 ok, 12, 1 lost coverage after the shift, 6 rejected.
  - Rugged: 20 ok, 17, 1 lost coverage after the shift, 2 rejected.
  - Across usable crops: median horizontal shift 242 m; median correlation 0.92 before registration and 0.99 after; median residual std after removing the vertical offset 2.6 m.
  - The heavy rejection of benign crops (low relief makes registration ambiguous) is a limitation: J1 benign crops have more relief than typical benign terrain.
- A smoke test of the run path on one J1 crop printed only completion flags.

## J1 outcome (recorded 2026-12-02, after the run; nothing above was changed)

- **Sample.** 60 crops, 6000 trips.
- **J1a, confirmed.** Registered CTX, every step: fused − mixed median −5.8 pts, CI [−7.6, −4.2]; fused better on 98% of crops; Holm p = 2e-10.
- **J1b, confirmed.** Fused, every step: CTX − none median −2.5 pts, CI [−5.1, −0.8]; 82% of crops; Holm p = 2e-7.
- **J1c, confirmed.** Fused, every step: CTX − E20 median +1.5 pts, CI [1.0, 2.2]; CTX worse on 93% of crops; Holm p = 2e-9.
- **Exploratory.**
  - CTX − E20M3 = −1.4 pts, CI [−2.0, −0.7]: real CTX error costs less than independent 3 m error.
  - CTX − CTXraw (unregistered) = −2.8 pts, CI [−5.4, −0.9].
  - CTXraw with the mixed belief and every-step replanning: 22.7% extra energy, 15% thrash.
  - By stratum (fused, every step), CTX vs none vs E20:
    - benign: 1.8 vs 1.8 vs 0.2%;
    - moderate: 3.3 vs 6.8 vs 1.7%;
    - rugged: 10.4 vs 46.2 vs 2.9%.
  - **With no prior,** fused every-step replanning (6.8%, thrash 9.7%) was worse than steepness-only (4.5%, 6.0%) on these crops. H7c covered only E40, so the "frequent replanning helps" claim must be limited to the case with a prior.

---

# Addendum v1.8 (2026-12-02): J2, realistic onboard sensing

Written before any J2 run. A code check on one main-run crop confirmed that the new sensing code with occlusion off and zero noise gives identical results to the previous code, for both beliefs and both replanning modes. Only "identical/different" was printed. Timing was also checked.

## Sensor models (`sensing.py`)

- **S0, perfect** (all earlier experiments): every cell within R is known exactly.
- **S1, occlusion.**
  - Camera at true height + 2.0 m (about the Perseverance mast camera height).
  - A cell within R is observed only if the line of sight to its surface is not blocked by true terrain (bilinear samples every half cell along the ray).
- **S3, occlusion + realistic stereo noise.**
  - Each observation at range r has height error N(0, σ(r)), σ(r) = 0.1 m · (r / 10 m)², i.e. 0.4 m at 20 m.
  - This is deliberately generous; rover stereo height precision within 20 m is usually better.
  - Each cell keeps its lowest-σ observation.
- **S4, occlusion + pessimistic noise:** σ0 = 0.4 m, i.e. 1.6 m at 20 m.

The planner only ever sees measured heights on observed cells. If the rover tries an edge that is truly too steep (noise can hide a slope), it stops (hazard stop), marks that edge failed and replans. Energy is always charged on the truth.

## Sample

The 60 J1 crops and the same pairs, with the same registered CTX priors. J2 asks whether J1's conclusions survive realistic sensing; the final confirmation on fresh crops is J3.

## Conditions

- **S1, S3, S4:** priors CTX and none × belief mixed and fused × replanning every step.
- **S3 only:** CTX, fused, steepness-only.
- **Other settings:** R = 20 m. Random seeds are crc32 of (product, pair, sensor, prior, belief, mode).
- **S0** comes from `j1_runs.csv`.

## Hypotheses (S3; crop unit; two-sided paired Wilcoxon; Holm family J2a–c, α = 0.05)

- **J2a.** CTX, every step: extra energy differs between fused and mixed. Expected: fused lower.
- **J2b.** Fused, every step: extra energy differs between CTX and no prior. Expected: CTX lower.
- **J2c.** CTX, fused: extra energy differs between every step and steepness-only. Expected: every step lower.

## Exploratory

- S1 and S4.
- Comparison with S0.
- Hazard stops, thrash.
- Strata analysed separately.

## J2 outcome (recorded 2026-12-03, after the run; nothing above was changed)

- **Sample.** 60 crops, 3900 new trips; S0 reused from J1.
- **J2a, confirmed.** S3, CTX, every step: fused − mixed median −8.2 pts, CI [−9.2, −6.4]; 98% of crops; Holm p = 7e-10.
- **J2b, confirmed.** S3, fused, every step: CTX − none −2.4 pts, CI [−4.8, −0.9]; 78% of crops; Holm p = 4e-7.
- **J2c, significant but in the OPPOSITE direction to the expectation.** S3, CTX, fused: every step − steepness-only +0.9 pts, CI [0.5, 1.3]; every step better on only 30% of crops; Holm p = 0.01.
  - With noisy, occluded sensing, replanning on every new observation costs more energy than replanning only when blocked.
  - The "frequent replanning helps" result (H7c) therefore holds only with perfect sensing.
- **Exploratory.**
  - Fusion gain (fused − mixed, CTX, every step) grows as sensing becomes less ideal: S0 −5.8, S1 −6.1, S3 −8.2, S4 −15.8 pts.
  - Hazard stops per trip (CTX, fused, every step): S1 0.007, S3 0.10, S4 0.39.

---

# Addendum v1.9 (2026-12-03): J3, final confirmatory test of the paper's claims on fresh crops

Written before any J3 crop is sampled or prepared. This is the final, one-shot confirmation; no further confirmatory tests are planned.

## Fixed final method

- **Terrain.** HiRISE 1 m DTEEC, 1.2 km crops, 4 m grid, strata as before.
- **Prior.** USGS CTX DTM, co-registered exactly as in v1.7: 20 m-step shift search within ±1 km; exclude crops with best correlation < 0.9 or incomplete coverage.
- **Sensing.** S3: occlusion with 2 m eye height; height noise σ(r) = 0.1 m · (r / 10 m)²; R = 20 m.
- **Belief.** Fused (σ_fuse = 40 m) unless the test compares beliefs.
- **Planner.** Exact minimum energy (Dijkstra) with hazard stops.
- **Physics.** As in the main protocol (C_rr = 0.10).

## Sample

- **Crops.** Crops never used in any earlier step, including crops tried and rejected during J1 preparation, in seeded sampling order. The sampler is extended with the same seed as needed.
- **Selection.** 20 per stratum, same pair-validity rule, 5 pairs per crop.

## Conditions per pair

- **CTX:** {mixed, fused} × {every step, steepness-only}.
- **No prior:** fused, steepness-only and every step.
- **Synthetic priors E8, E20, E40, E100** (block mean of truth): fused, steepness-only.

## Hypotheses

Crop is the unit; Holm family F1–F6, α = 0.05; two-sided unless noted.

- **F1.** CTX, every step: extra energy differs between fused and mixed. Expected: fused lower.
- **F2.** CTX, steepness-only: extra energy differs between fused and mixed. Expected: fused lower or equal.
- **F3.** Fused, steepness-only: extra energy differs between CTX and no prior. Expected: CTX lower.
- **F4.** Fused, steepness-only: Spearman correlation between crop p90 slope and the gap (no prior − CTX) is positive. One-sided.
- **F5.** CTX, fused: extra energy differs between every step and steepness-only. Expected: every step higher, as in J2c.
- **F6.** Fused, steepness-only: extra energy increases across E8, E20, E40, E100 and no prior. Page trend test, one-sided.

## Reporting

- All cells, with bootstrap CIs.
- Thrash and hazard stops.
- Strata analysed separately.
- Effect sizes with CIs.
## v1.9 change log

- 2026-12-03, sampling: the seeded sampler was extended to 739 crops (same seed and order).
- 2026-12-03, J3 prep: 60 fresh crops (20 per stratum); none overlaps any crop used or tried before.
  - Benign: 20 ok, 17 without full CTX, 17 rejected for registration.
  - Moderate: 20 ok, 18, 5.
  - Rugged: 20 ok, 9, 0, plus 1 excluded for pairs.
  - Median shift 245 m, median registered correlation 0.99, median residual std 2.6 m.

  The prep ran in two passes: a first pass over the 478-crop order, then a resumed pass over the 739-crop order, with no change to the selection rule.
- A smoke test of the steepness-only S3 path on one J1 crop printed only completion.

## J3 outcome (recorded 2026-12-03, after the run; nothing above was changed)

- **Sample.** 60 fresh crops, 3000 trips; final method (registered CTX, S3 sensing).
- **F1, confirmed.** CTX, every step: fused − mixed median −6.3 pts, CI [−7.6, −5.1]; fused better on 100% of crops; Holm p = 7e-11.
- **F2, confirmed.** CTX, steepness-only: fused − mixed −0.6 pts, CI [−1.1, −0.1]; 72% of crops; Holm p = 0.002.
- **F3, confirmed.** Fused, steepness-only: CTX − none −1.0 pts, CI [−2.8, −0.4]; 82% of crops; Holm p = 8e-7.
- **F4, confirmed.** Spearman(p90 slope, none − CTX) ρ = 0.74, CI [0.58, 0.85]; Holm p = 3e-11.
- **F5, NOT confirmed.** CTX, fused: every step − steepness-only +0.5 pts, CI [−0.2, 1.0]; p = 0.18. The direction matches J2c, but the effect is not significant on these crops.
- **F6, confirmed.** Page trend; medians are E8 1.6, E20 2.7, E40 3.0, E100 3.9 and none 5.5%; Holm p = 5e-29.
- **By stratum** (fused, steepness-only), CTX vs none:
  - benign: 1.7 vs 1.6%;
  - moderate: 4.6 vs 6.4%;
  - rugged: 10.7 vs 21.0%.
