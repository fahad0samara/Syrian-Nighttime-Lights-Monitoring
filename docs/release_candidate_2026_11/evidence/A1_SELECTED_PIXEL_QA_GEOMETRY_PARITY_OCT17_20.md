# Selected-pixel QA and geometry parity — 17–20 October 2026

**Status: completed descriptive diagnostic**

- Fixed residual-tail sample: **452** cells.
- Geometry-selected L1B QA=0: **452/452**.
- Nearest-centre proxy L1B QA=0: **452/452**.
- Geometry-selected geolocation quality=0: **452/452**.
- Nearest-centre proxy geolocation quality=0: **452/452**.
- A1 QF_DNB=0: **452/452**.
- Selected source pixel equals nearest-centre proxy: **0/452**.

- Selected-minus-nearest sensor zenith: median **0.010°**, range **-0.070° to 0.060°**.
- Selected source pixel distance from A1 grid centre: median **230.3 m**; nearest-centre proxy distance median **181.2 m**.

## Interpretation

Both candidate pixels pass the available L1B QA and geolocation-quality flags in every case. Therefore those flags do not explain why the geometry-selected pixel rather than the nearest-centre proxy matches A1 radiance. The selected pixels are distinct from the nearest-centre proxy in all 452 cases. Small sensor-zenith differences do not identify the selection rule.

The A1 output cloud mask reports 1 snow/ice, 0 shadow and 8 cirrus flags in this sample. It is not the original VNP35_L2/VJ135_L2 VCM input consumed upstream. The original VCM granules are not locally available, so this output-mask screen cannot establish selection causality.

## Limitations

- Both the geometry-selected pixel and the V7 nearest-centre proxy have L1B QA=0 and geolocation quality=0 in all 452 cases; these QA fields therefore do not discriminate between the two candidates in this sample.
- The selected source pixel is not the same raw pixel as the nearest-centre proxy in any of the 452 cases.
- The median sensor-zenith difference is small, but similarity does not identify the upstream selection rule.
- A1 QF_Cloud_Mask is a gridded output mask, not the original VNP35_L2/VJ135_L2 VCM input mask.
- This is a fixed residual-tail sample, not a representative sample of all Syrian A1 pixels; descriptive summaries cannot establish selection causality.
- No L2G algorithm, radiance correction, or production-data change is inferred.

Input CSV SHA-256: `a610d45b802e96b3f893ef03de2c2232c9db48b9b5028a57f20999558cae266c`
Fingerprint JSON SHA-256: `42244c300d6c0557cf9399defa710ba88793b6e45e6774d7c05f42d3c2f72779`

Reproduction: `scripts/audit_a1_selected_pixel_qa_geometry_parity_oct17_20.py --project-root <local-project-root>`.
