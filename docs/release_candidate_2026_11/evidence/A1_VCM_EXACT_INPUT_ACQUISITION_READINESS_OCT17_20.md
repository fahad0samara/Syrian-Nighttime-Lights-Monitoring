# Exact A1 VCM input acquisition readiness — 17–20 October 2026

**Decision: do not download until GET authorization is confirmed.**

- A1 granules inspected: **16**.
- Exact VCM files referenced: **39**.
- All exact filenames present in HEAD inventory: **True**.
- All HEAD statuses HTTP 200: **True**.
- Expected exact VCM payload: **190620669 bytes (190.621 MB decimal)**.
- Free space on project volume at audit: **1.310 GB decimal**.
- Storage gate with 15% reserve: **PASS_WITH_15_PERCENT_RESERVE**.

## Product breakdown

| Product | Exact files | HEAD 200 | Expected MB |
|---|---:|---:|---:|
| VNP35_L2 | 22 | 22 | 107.426 |
| VJ135_L2 | 17 | 17 | 83.195 |

## Authorization gate

HTTP HEAD 200 is not proof that HTTP GET is authorized. The prior LAADS readiness record documents a product-terms / `LICENSE_REQUIRED` gate for VNP35_L2 and VJ135_L2. No GET was attempted and no files were downloaded. Confirm the product terms have been accepted in the user’s NASA/LAADS account before attempting a small authorized GET.

## Limits

- HEAD status and Content-Length establish URL response and expected size only; they do not prove GET authorization or accepted product terms.
- This covers the exact A1-declared VCM inputs for 17-20 October only, not the other A1 intermediate pointer families.
- The VCM mask is upstream context and still does not by itself reveal the complete L2G pixel-selection algorithm.

HEAD inventory SHA-256: `d5ad04a0216491f69740292cb47613db8ff2f3ab990eb59a109a22fa97a6fa48`

Reproduction: `scripts/audit_a1_vcm_exact_input_acquisition_readiness_oct17_20.py --project-root <local-project-root>`.
