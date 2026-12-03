# Exploratory: why frequent replanning cost more energy (not confirmatory)

Run on 2026-11-30 on 12 crops already used in the main run (6 rugged, 6 moderate), 3 pairs each, R = 20 m. Code: `explore_h7.py`; outputs `explore_h7_runs.csv` and `explore_h7_fused_runs.csv`.

## Steps

1. **Replanning-interval sweep with the existing planner ("mixed").** Every 1, 2, 5, 10 and 25 steps, plus steepness-only.
   - The effect of the interval is not monotone.
   - With a coarse or noisy prior, or no prior, periodic replanning is worse than steepness-only. This is the opposite of Dean (2013).
2. **Online energy calibration of the prior** (rescale prior energies to match sensed edges). Almost no effect. The mean bias of prior edge energy is small (about 2%), so a global bias is not the cause.
3. **Diagnosis.** The mixed belief takes each edge's Δz from the truth if both ends are sensed and from the prior otherwise. This breaks path-independence of elevation:
   - The rover can descend inside the sensed disk "for free" (downhill costs 0).
   - It then continues on prior elevations that do not know it is now lower.
   - The planner therefore never charges for regaining lost altitude, and frequent replanning exploits this repeatedly.
4. **Fix ("fused").** One consistent elevation map: true z where sensed; elsewhere, prior z plus a smooth correction (a normalized Gaussian average of true − prior with σ = 40 m). Energy comes from this one map; feasibility is as before.

## Result: median crop-level extra energy (%)

| Prior | Mode | Mixed | Fused |
|---|---|---|---|
| E40 (M0) | steep-only | 6.0 | 4.4 |
| E40 (M0) | every 1 | 6.2 | 4.0 |
| E8 | steep-only | 2.3 | 2.0 |
| E8 | every 1 | 1.9 | 0.6 |
| E40 + 2 m pebble (M1) | steep-only | 8.1 | 6.3 |
| E40 + 2 m pebble (M1) | every 1 | 11.8 | 4.0 |
| none | steep-only | 10.4 | 6.6 |
| none | every 1 | 26.3 | 8.0 |

- **Thrash.** Fused: 0 in every cell. Mixed: 3–8%.
- **Every 1 minus steep-only (fused).** −1.2, −1.1, −1.3 and −0.05 pts for E40, E8, M1 and none, so frequent replanning helps or is neutral, as in Dean.

## Implication

Part of the H4 thrash and of the "periodic replanning costs more" findings comes from the mixed belief model, not from the terrain. Any confirmatory claim about replanning frequency or thrash must be re-tested with the fused planner on held-out crops.
