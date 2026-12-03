# EXPLORATORY (not pre-registered): steepness-only replanning vs. replanning every 20 m

Setup: 40 crops (moderate + rugged), 5 pairs each, priors {8 m, 20 m, none}, R {20, 60} m. Values are the median over crops of extra energy vs. the oracle (%).

| stratum | replanning | R | 8 m prior | 20 m prior | no prior |
|---|---|---|---|---|---|
| moderate | steepness only | 20 | 3.1 | 5.0 | 6.2 |
| moderate | steepness only | 60 | 2.6 | 4.4 | 6.3 |
| moderate | every 20 m | 20 | 3.4 | 6.5 | 13.7 |
| moderate | every 20 m | 60 | 0.8 | 2.1 | 5.9 |
| rugged | steepness only | 20 | 2.1 | 5.3 | 15.4 |
| rugged | steepness only | 60 | 1.8 | 3.6 | 16.1 |
| rugged | every 20 m | 20 | 2.5 | 4.6 | 109.0 |
| rugged | every 20 m | 60 | 0.9 | 1.9 | 75.0 |

H3-style contrast (prior none→20 m at R = 20, versus R 20→60 with no prior):

- **Steepness-only replanning:** A = 3.3, B = −0.1, A − B = 2.8 pts (p = 1e-7).
- **Replanning every 20 m:** A = 20.8, B = 10.7, A − B = 11.5 pts (p = 2e-7).

Reading:

- **Prior resolution matters more than sensing range under both replanning rules.** The direction of H3 holds.
- **"Sensing range barely matters" was partly an artifact of steepness-only replanning.** When the robot replans on the energy information it senses, a longer sensor range clearly helps if it also has a decent prior.
- **Without a prior, frequent replanning makes rugged terrain much worse** (median +75% to +109%). The likely cause is optimism: unknown ground is assumed flat, so the robot keeps redirecting toward routes that look cheap and then discovers climbs.
  - This must be checked on individual trajectories before any claim is made.
  - It points to a possible further result: the best replanning policy depends on the quality of the prior.

## Trajectory check (2026-11-29)

The worst case is PSP_006855_1750 pair 4, in the rugged stratum (p90 slope 40°):

| rover | distance | energy | replans | climb |
|---|---|---|---|---|
| oracle | 482 m | 561 kJ | — | 42 m |
| no prior, steepness-only replanning | 614 m | 647 kJ | — | — |
| no prior, replanning every 20 m | 14,043 m | 11,235 kJ | 1749 | 898 m (and 858 m of descent) |
| 20 m prior, replanning every 20 m | 492 m | 567 kJ | — | — |

Figure: `fig_thrash_check.png`.

**Diagnosis: genuine behaviour, not a code bug.**

- The rover sees that its direct route climbs about 42 m, which costs m g Δz/η ≈ 266 kJ.
- Unknown ground is assumed flat, so it costs only about 0.63 kJ per metre.
- Detouring up to roughly 400 m into unknown terrain therefore looks cheaper. Each detour then reveals new climbs, so the rover keeps sweeping down and back up a large slope.
- With no regenerative braking, going down is free, but every climb back up is paid for.
- Even a 20 m prior removes the problem.

**Status.** This is an exploratory observation. To use it in a paper, it must be stated as a new hypothesis (H4) and tested on held-out crops that were not part of the 60 analysed crops. 100 such crops are available.
