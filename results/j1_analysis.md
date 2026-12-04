## J1: real CTX priors

|                                   |   median_extra_energy_pct |   mean_thrash |   mean_success |
|:----------------------------------|--------------------------:|--------------:|---------------:|
| ('CTX', 'fused', 'every1')        |                     3.16  |         0     |          1     |
| ('CTX', 'fused', 'steep_only')    |                     3.737 |         0     |          1     |
| ('CTX', 'mixed', 'every1')        |                     9.759 |         0.003 |          1     |
| ('CTX', 'mixed', 'steep_only')    |                     4.4   |         0     |          1     |
| ('CTXraw', 'fused', 'every1')     |                     7.282 |         0.023 |          1     |
| ('CTXraw', 'fused', 'steep_only') |                     5.072 |         0.017 |          1     |
| ('CTXraw', 'mixed', 'every1')     |                    22.723 |         0.15  |          1     |
| ('CTXraw', 'mixed', 'steep_only') |                     5.944 |         0.063 |          1     |
| ('E20', 'fused', 'every1')        |                     1.327 |         0     |          1     |
| ('E20', 'fused', 'steep_only')    |                     2.579 |         0     |          1     |
| ('E20', 'mixed', 'every1')        |                     3.542 |         0     |          1     |
| ('E20', 'mixed', 'steep_only')    |                     3.021 |         0     |          1     |
| ('E20M3', 'fused', 'every1')      |                     4.488 |         0     |          1     |
| ('E20M3', 'fused', 'steep_only')  |                     6.282 |         0.003 |          1     |
| ('E20M3', 'mixed', 'every1')      |                    17.286 |         0     |          1     |
| ('E20M3', 'mixed', 'steep_only')  |                     8.649 |         0     |          1     |
| ('none', 'fused', 'every1')       |                     6.842 |         0.097 |          0.997 |
| ('none', 'fused', 'steep_only')   |                     4.493 |         0.06  |          1     |
| ('none', 'mixed', 'every1')       |                    16.963 |         0.177 |          0.943 |
| ('none', 'mixed', 'steep_only')   |                     4.729 |         0.067 |          0.993 |

Fused, every step, median extra energy (%) by stratum:

|                        |     x |
|:-----------------------|------:|
| ('benign', 'CTX')      |  1.8  |
| ('benign', 'CTXraw')   |  2.41 |
| ('benign', 'E20')      |  0.24 |
| ('benign', 'E20M3')    |  3.72 |
| ('benign', 'none')     |  1.84 |
| ('moderate', 'CTX')    |  3.34 |
| ('moderate', 'CTXraw') |  5.95 |
| ('moderate', 'E20')    |  1.69 |
| ('moderate', 'E20M3')  |  5.11 |
| ('moderate', 'none')   |  6.84 |
| ('rugged', 'CTX')      | 10.39 |
| ('rugged', 'CTXraw')   | 19.84 |
| ('rugged', 'E20')      |  2.85 |
| ('rugged', 'E20M3')    |  6    |
| ('rugged', 'none')     | 46.19 |

```
{
 "n_crops": 60,
 "n_trips": 6000,
 "tests": [
  {
   "test": "J1a",
   "comparison": "CTX/fused/every1 - CTX/mixed/every1 (pts)",
   "n": 60,
   "median_diff": -5.804902178831893,
   "ci95": [
    -7.621407033458648,
    -4.1713115874900675
   ],
   "frac_negative": 0.9833333333333333,
   "p": 8.016241871760066e-11,
   "p_holm": 2.4048725615280195e-10
  },
  {
   "test": "J1b",
   "comparison": "CTX/fused/every1 - none/fused/every1 (pts)",
   "n": 60,
   "median_diff": -2.497464818687604,
   "ci95": [
    -5.112859272479358,
    -0.769049788015659
   ],
   "frac_negative": 0.8166666666666667,
   "p": 2.0221290441362343e-07,
   "p_holm": 2.0221290441362343e-07
  },
  {
   "test": "J1c",
   "comparison": "CTX/fused/every1 - E20/fused/every1 (pts)",
   "n": 60,
   "median_diff": 1.4633109486423457,
   "ci95": [
    0.978571206935903,
    2.203637859763141
   ],
   "frac_negative": 0.06666666666666667,
   "p": 7.899273547265943e-10,
   "p_holm": 1.5798547094531885e-09
  }
 ],
 "registration": {
  "median_abs_shift_m": 242.48571034191013,
  "median_r_nominal": 0.9248268367830549,
  "median_r_registered": 0.9912070918694391,
  "median_resid_std_m": 2.6262595635313737,
  "excluded": {
   "ok": 60,
   "no_full_ctx": 53,
   "rejected_registration": 37,
   "rejected_coverage_after_shift": 2
  }
 },
 "explore_CTX_minus_E20M3_pts": {
  "median": -1.3552936375842075,
  "ci95": [
   -1.985062111528979,
   -0.7402519782708293
  ]
 },
 "explore_CTX_minus_CTXraw_pts": {
  "median": -2.8065567189994733,
  "ci95": [
   -5.41918694678858,
   -0.8784062081112799
  ]
 }
}
```
