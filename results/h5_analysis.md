## H5: prior compression (held-out crops)

|                                       |   median_extra_energy_pct |   mean_thrash_rate |   mean_success |
|:--------------------------------------|--------------------------:|-------------------:|---------------:|
| ('moderate', 'E20', 20, 'every20m')   |                     4.804 |               0    |           1    |
| ('moderate', 'E20', 20, 'steep_only') |                     3.79  |               0    |           1    |
| ('moderate', 'E20', 40, 'every20m')   |                     2.15  |               0    |           1    |
| ('moderate', 'E40', 20, 'every20m')   |                     7.522 |               0    |           1    |
| ('moderate', 'E40', 20, 'steep_only') |                     4.841 |               0    |           1    |
| ('moderate', 'E40', 40, 'every20m')   |                     3.295 |               0    |           1    |
| ('moderate', 'EK20', 20, 'every20m')  |                     4.804 |               0    |           1    |
| ('moderate', 'EK20', 40, 'every20m')  |                     2.15  |               0    |           1    |
| ('moderate', 'EK40', 20, 'every20m')  |                     7.522 |               0    |           1    |
| ('moderate', 'EK40', 40, 'every20m')  |                     3.295 |               0    |           1    |
| ('moderate', 'K20', 20, 'every20m')   |                     6.576 |               0    |           1    |
| ('moderate', 'K20', 20, 'steep_only') |                     7.215 |               0    |           1    |
| ('moderate', 'K20', 40, 'every20m')   |                     3.342 |               0    |           1    |
| ('moderate', 'K40', 20, 'every20m')   |                     6.645 |               0    |           1    |
| ('moderate', 'K40', 20, 'steep_only') |                     7.282 |               0    |           1    |
| ('moderate', 'K40', 40, 'every20m')   |                     4.011 |               0    |           1    |
| ('moderate', 'KE20', 20, 'every20m')  |                     6.153 |               0    |           1    |
| ('moderate', 'KE20', 40, 'every20m')  |                     3.342 |               0    |           1    |
| ('moderate', 'KE40', 20, 'every20m')  |                     6.645 |               0    |           1    |
| ('moderate', 'KE40', 40, 'every20m')  |                     3.737 |               0    |           1    |
| ('moderate', 'none', 20, 'every20m')  |                    22.485 |               0.05 |           1    |
| ('moderate', 'none', 40, 'every20m')  |                    15.107 |               0.06 |           1    |
| ('rugged', 'E20', 20, 'every20m')     |                     5.323 |               0    |           1    |
| ('rugged', 'E20', 20, 'steep_only')   |                     3.79  |               0    |           1    |
| ('rugged', 'E20', 40, 'every20m')     |                     2.39  |               0    |           1    |
| ('rugged', 'E40', 20, 'every20m')     |                     8.638 |               0    |           1    |
| ('rugged', 'E40', 20, 'steep_only')   |                     6.935 |               0    |           1    |
| ('rugged', 'E40', 40, 'every20m')     |                     4.918 |               0    |           1    |
| ('rugged', 'EK20', 20, 'every20m')    |                     5.331 |               0    |           1    |
| ('rugged', 'EK20', 40, 'every20m')    |                     2.39  |               0    |           1    |
| ('rugged', 'EK40', 20, 'every20m')    |                     8.638 |               0    |           1    |
| ('rugged', 'EK40', 40, 'every20m')    |                     4.206 |               0    |           1    |
| ('rugged', 'K20', 20, 'every20m')     |                     6.031 |               0    |           1    |
| ('rugged', 'K20', 20, 'steep_only')   |                     7.926 |               0    |           1    |
| ('rugged', 'K20', 40, 'every20m')     |                     3.878 |               0    |           1    |
| ('rugged', 'K40', 20, 'every20m')     |                     9.84  |               0    |           1    |
| ('rugged', 'K40', 20, 'steep_only')   |                     9.656 |               0    |           1    |
| ('rugged', 'K40', 40, 'every20m')     |                     7.645 |               0    |           1    |
| ('rugged', 'KE20', 20, 'every20m')    |                     8.323 |               0    |           1    |
| ('rugged', 'KE20', 40, 'every20m')    |                     4.458 |               0    |           1    |
| ('rugged', 'KE40', 20, 'every20m')    |                     9.45  |               0    |           1    |
| ('rugged', 'KE40', 40, 'every20m')    |                     7.956 |               0    |           1    |
| ('rugged', 'none', 20, 'every20m')    |                    74.79  |               0.22 |           0.96 |
| ('rugged', 'none', 40, 'every20m')    |                    77.232 |               0.25 |           0.99 |

```
{
 "n_crops": 40,
 "n_trips": 4400,
 "tests": [
  {
   "test": "H5a",
   "metric": "extra energy (pct points)",
   "comparison": "K40 - E40",
   "n": 40,
   "median_diff": 0.6153079755214304,
   "mean_diff": 0.3767711751040584,
   "ci95_median": [
    -0.30641593517005855,
    1.4512256871448657
   ],
   "frac_K_better": 0.4,
   "p": 0.27069234351074556,
   "p_holm": 0.5413846870214911
  },
  {
   "test": "H5b",
   "metric": "extra energy (pct points)",
   "comparison": "K20 - E20",
   "n": 40,
   "median_diff": 1.4854736071564554,
   "mean_diff": 1.6039574025873002,
   "ci95_median": [
    0.7679345123826009,
    2.141731184133457
   ],
   "frac_K_better": 0.225,
   "p": 5.078317190054804e-05,
   "p_holm": 0.00015234951570164412
  },
  {
   "test": "H5c",
   "metric": "thrash rate",
   "comparison": "K40 - E40",
   "n": 40,
   "median_diff": 0.0,
   "mean_diff": 0.0,
   "ci95_median": [
    0.0,
    0.0
   ],
   "frac_K_better": 0.0,
   "p": 1.0,
   "p_holm": 1.0
  }
 ],
 "decomp_c40_median_extra_pct": {
  "E": 7.682960946758258,
  "K": 8.216403081417708,
  "EK": 7.682960946758258,
  "KE": 8.392905475102504
 },
 "decomp_c40_mean_thrash": {
  "E": 0.0,
  "K": 0.0,
  "EK": 0.0,
  "KE": 0.0
 },
 "none_median_extra_pct": 34.27326995249503,
 "none_mean_thrash": 0.135
}
```
