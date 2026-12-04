## J2: realistic onboard sensing

|                                       |   median_extra_energy_pct |   mean_thrash |   mean_success |   mean_hazard_stops |
|:--------------------------------------|--------------------------:|--------------:|---------------:|--------------------:|
| ('S0', 'CTX', 'fused', 'every1')      |                     3.16  |         0     |          1     |               0     |
| ('S0', 'CTX', 'fused', 'steep_only')  |                     3.737 |         0     |          1     |               0     |
| ('S0', 'CTX', 'mixed', 'every1')      |                     9.759 |         0.003 |          1     |               0     |
| ('S0', 'CTX', 'mixed', 'steep_only')  |                     4.4   |         0     |          1     |               0     |
| ('S0', 'none', 'fused', 'every1')     |                     6.842 |         0.097 |          0.997 |               0     |
| ('S0', 'none', 'fused', 'steep_only') |                     4.493 |         0.06  |          1     |               0     |
| ('S0', 'none', 'mixed', 'every1')     |                    16.963 |         0.177 |          0.943 |               0     |
| ('S0', 'none', 'mixed', 'steep_only') |                     4.729 |         0.067 |          0.993 |               0     |
| ('S1', 'CTX', 'fused', 'every1')      |                     3.606 |         0     |          1     |               0.007 |
| ('S1', 'CTX', 'mixed', 'every1')      |                    10.393 |         0     |          1     |               0     |
| ('S1', 'none', 'fused', 'every1')     |                     7.202 |         0.093 |          0.997 |               0.017 |
| ('S1', 'none', 'mixed', 'every1')     |                    18.009 |         0.17  |          0.943 |               0.02  |
| ('S3', 'CTX', 'fused', 'every1')      |                     4.638 |         0     |          1     |               0.103 |
| ('S3', 'CTX', 'fused', 'steep_only')  |                     4.029 |         0     |          1     |               0.06  |
| ('S3', 'CTX', 'mixed', 'every1')      |                    12.641 |         0.007 |          1     |               0.097 |
| ('S3', 'none', 'fused', 'every1')     |                     7.377 |         0.09  |          0.997 |               0.103 |
| ('S3', 'none', 'mixed', 'every1')     |                    20.664 |         0.17  |          0.943 |               0.283 |
| ('S4', 'CTX', 'fused', 'every1')      |                     7.722 |         0.003 |          1     |               0.393 |
| ('S4', 'CTX', 'mixed', 'every1')      |                    23.905 |         0.01  |          1     |               0.377 |
| ('S4', 'none', 'fused', 'every1')     |                    11.13  |         0.08  |          0.997 |               0.5   |
| ('S4', 'none', 'mixed', 'every1')     |                    31.876 |         0.193 |          0.947 |               1.583 |

```
{
 "n_crops": 60,
 "n_trips_j2": 3900,
 "tests": [
  {
   "test": "J2a",
   "comparison": "S3/CTX/fused/every1 - S3/CTX/mixed/every1 (pts)",
   "n": 60,
   "median_diff": -8.166939834267916,
   "ci95": [
    -9.2228853745926,
    -6.398684720956392
   ],
   "frac_negative": 0.9833333333333333,
   "p": 2.436111642215661e-10,
   "p_holm": 7.308334926646983e-10
  },
  {
   "test": "J2b",
   "comparison": "S3/CTX/fused/every1 - S3/none/fused/every1 (pts)",
   "n": 60,
   "median_diff": -2.3875488169816994,
   "ci95": [
    -4.78655021872403,
    -0.8636383796835179
   ],
   "frac_negative": 0.7833333333333333,
   "p": 2.1885093424322652e-07,
   "p_holm": 4.3770186848645304e-07
  },
  {
   "test": "J2c",
   "comparison": "S3/CTX/fused/every1 - S3/CTX/fused/steep_only (pts)",
   "n": 60,
   "median_diff": 0.8780248650800025,
   "ci95": [
    0.5280118546989688,
    1.2705292207270527
   ],
   "frac_negative": 0.3,
   "p": 0.0099788581850283,
   "p_holm": 0.0099788581850283
  }
 ],
 "fusion_gain_S0_pts": {
  "median": -5.804902178831893,
  "ci95": [
   -7.621407033458648,
   -4.1713115874900675
  ]
 },
 "fusion_gain_S1_pts": {
  "median": -6.142549848591787,
  "ci95": [
   -7.168797681099735,
   -3.6955478406817606
  ]
 },
 "fusion_gain_S3_pts": {
  "median": -8.166939834267916,
  "ci95": [
   -9.2228853745926,
   -6.398684720956392
  ]
 },
 "fusion_gain_S4_pts": {
  "median": -15.840108302907469,
  "ci95": [
   -17.219188476736186,
   -12.337386437489377
  ]
 }
}
```
