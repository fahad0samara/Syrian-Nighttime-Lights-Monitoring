# SNPP Issue 871 downstream A2/A3 InputPointer lineage

Authenticated metadata-only OPeNDAP DAS snapshots for 104 daily VNP46A2 granules and four monthly VNP46A3 granules. All 108 requests succeeded.

## Confirmed chain

- Every one of 104 A2 DAS records contains an InputPointer and exposes PGEVersion 2.0.5. Each names one daily A1 input. The A2 InputPointer records also expose 104 VNP04LGA and 104 VNPLG09GA ancillary references. ProcessVersion was not exposed in these A2 DAS responses.
- All four A3 monthly DAS records expose PGEVersion 2.0.5 and ProcessVersion 002. Together they name 120 daily A1 and 118 daily A2 inputs for August and September 2024.
- The four A3 DAS InputPointer sets match the corresponding local VNP46A3 HDF5 InputPointer sets exactly (4/4).
- All 92 A1 granules in the Issue 871 A1 inventory are named by the two monthly A3 composites. Their existing SDR crosswalk resolves 210 unique SDR records: 146 name the older LUT v3.1.0.35_20240809 and 64 name the later v3.1.0.36_20240913.
- The A3 monthly InputPointer includes additional daily inputs outside the Issue 871 inventory window; these are expected monthly inputs, not failed matches. Ten A2 CMR granules dated 1-5 October are not inputs to the August/September A3 composites.

This closes the missing A2/A3 InputPointer metadata gap for the Issue 871 window and the August/September 2024 monthly composites. It proves which input granules are named by the processing lineage, not their per-pixel contribution or the causal radiometric impact of the older LUT. No science payloads were downloaded; no raw or production data were modified; no correction was applied.

Full reconciliation: summary.json. DAS snapshots and CSV crosswalk are SHA-256 inventoried in artifact_hashes.json.
