# A1 Granule index to DNB pointer validation — 17–20 October 2026

**Status: PASS**

- Geometry-fingerprint rows checked: **452**.
- Unique A1 granules opened: **14**.
- Exact `Granule[index]` → `InputPointer_DNB[index]` basename matches: **452/452**.
- Mismatches or missing inputs: **0**.

The check reopens each A1 HDF5 granule and verifies the exact filename at the recorded zero-based `granule_index`. It does not infer pointer identity from acquisition-time proximity.

## Interpretation limits
- This verifies the exact A1 Granule-index to InputPointer_DNB filename relationship for the fixed 452-row geometry-fingerprint sample.
- It does not prove why the upstream L2G processor selected that source swath or which within-swath pixel-selection rule it used.
- It does not validate the separate InputPointer_L2G_DNB, InputPointer_L2G_PNTR, or InputPointer_CM intermediate lineage.
- The October 1-8 UTC_Time versus InputPointer_L2G_DNB nearest-HHMM comparison is a different diagnostic: it uses a different pointer attribute and compares pixel-time medians with filename acquisition tokens. It must not be used to overturn this direct index check or to infer the L2G selection algorithm.

Fingerprint JSON SHA-256: `42244c300d6c0557cf9399defa710ba88793b6e45e6774d7c05f42d3c2f72779`

Reproduction: `scripts/audit_a1_granule_index_to_dnb_pointer_oct17_20.py --project-root <local-project-root>`.
