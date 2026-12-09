# A1/L1B Geometry Fingerprint - Alternate-Swath Negative Control

- Status: **PASS**
- Fixed sample: **452 / 452** residual-tail rows
- Alternate control swaths: **14**
- Target/control comparisons: **528**
- Exact eight-field false matches: **0**
- Tolerance: exact packed-value equality (0 raw units)
- Radiance values: not used in matching

## Control results

| Alternate GEO swath | Targets tested | Eligible pixels | Targets with a match |
|---|---:|---:|---:|
| `VJ103DNB.A2026291.0036.021.2026291060024.nc` | 77 | 13,130,464 | 0 |
| `VJ103DNB.A2026291.2236.021.2026292035800.nc` | 9 | 13,060,392 | 0 |
| `VJ103DNB.A2026292.0018.021.2026292062859.nc` | 73 | 13,130,827 | 0 |
| `VJ103DNB.A2026292.2218.021.2026293044727.nc` | 47 | 13,064,982 | 0 |
| `VJ103DNB.A2026293.2336.021.2026294035907.nc` | 6 | 13,131,057 | 0 |
| `VJ103DNB.A2026293.2342.021.2026294035910.nc` | 6 | 13,066,559 | 0 |
| `VNP03DNB.A2026290.0036.002.2026290084731.nc` | 88 | 13,008,483 | 0 |
| `VNP03DNB.A2026290.2236.002.2026291070030.nc` | 38 | 13,007,324 | 0 |
| `VNP03DNB.A2026291.0018.002.2026291083052.nc` | 36 | 13,071,184 | 0 |
| `VNP03DNB.A2026291.2218.002.2026292064557.nc` | 88 | 13,006,621 | 0 |
| `VNP03DNB.A2026291.2354.002.2026292081557.nc` | 52 | 13,008,580 | 0 |
| `VNP03DNB.A2026292.0000.002.2026292081557.nc` | 3 | 13,073,756 | 0 |
| `VNP03DNB.A2026292.2336.002.2026293062006.nc` | 1 | 13,073,575 | 0 |
| `VNP03DNB.A2026292.2342.002.2026293062005.nc` | 4 | 13,004,033 | 0 |

## Interpretation

No target's eight-field packed geometry tuple matched any eligible pixel in the tested alternate same-day/platform GEO swaths. This supports empirical source-swath specificity for this fixed sample and local inventory, but does not prove the internal L2G selection rule or establish a universal false-match rate.

## Reproduction

Run from a checkout containing this script, with the original local project data available:

```powershell
python scripts/audit_a1_l1b_geometry_fingerprint_negative_controls_oct17_20.py `
  --project-root 'C:/path/to/Syrian Nighttime Lights Monitoring' `
  --output-json 'docs/release_candidate_2026_11/evidence/A1_L1B_GEOMETRY_NEGATIVE_CONTROL_OCT17_20.json'
```

The JSON report records exact sample indices, per-swath results, input file sizes/timestamps/SHA-256 hashes, and limitations.
