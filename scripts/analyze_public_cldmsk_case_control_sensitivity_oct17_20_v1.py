from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import binomtest, norm

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/new_study_2026"
PAIR_CSV = OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_PAIR_COMPARISON_OCT17_20_V1.csv"
DETAIL_CSV = OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_PIXEL_MATCHES_OCT17_20_V1.csv"
BASE_ANALYSIS = OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_ANALYSIS_OCT17_20_V1.json"
ACQUISITION = (
    ROOT
    / "data/raw/new_study_2026/public_cldmsk_l2_oct17_20/PUBLIC_CLDMSK_ACQUISITION_MANIFEST_OCT17_20_V1.json"
)
JSON_OUT = OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_SENSITIVITY_OCT17_20_V1.json"
MD_OUT = OUT / "A1_PUBLIC_CLDMSK_CASE_CONTROL_INTERPRETATION_OCT17_20_V1.md"


def mcnemar(cases: list, controls: list) -> dict:
    pairs = [(a, b) for a, b in zip(cases, controls) if a is not None and b is not None]
    a = sum(x == 1 and y == 0 for x, y in pairs)
    b = sum(x == 0 and y == 1 for x, y in pairs)
    discordant = a + b
    return {
        "complete_pairs": len(pairs),
        "case_yes_control_no": a,
        "case_no_control_yes": b,
        "matched_odds_ratio": a / b if b else None,
        "discordant_pairs": discordant,
        "p_exact_two_sided": float(binomtest(min(a, b), discordant, 0.5).pvalue)
        if discordant
        else 1.0,
    }


def conditional_logit(
    cases: dict, controls: dict, pair_ids: list[int], field: str
) -> dict:
    def vector(row: dict) -> np.ndarray:
        return np.asarray(
            [
                float(row[field] == "True"),
                float(row["selected_surface_type"] == "land"),
                float(row["selected_surface_type"] == "coastal_or_shallow_water"),
                np.log1p(float(row["a1_radiance_nw"])),
            ],
            dtype=float,
        )

    delta = np.vstack([vector(cases[i]) - vector(controls[i]) for i in pair_ids])

    def objective(beta: np.ndarray) -> float:
        return float(np.logaddexp(0.0, -(delta @ beta)).sum())

    def gradient(beta: np.ndarray) -> np.ndarray:
        return -(delta * expit(-(delta @ beta))[:, None]).sum(axis=0)

    fit = minimize(objective, np.zeros(delta.shape[1]), jac=gradient, method="BFGS")
    beta = fit.x
    z = delta @ beta
    weights = expit(z) * expit(-z)
    hessian = (delta.T * weights) @ delta
    covariance = np.linalg.pinv(hessian)
    se = np.sqrt(np.maximum(np.diag(covariance), 0.0))
    names = [
        field,
        "surface_land_vs_desert",
        "surface_coastal_vs_desert",
        "log1p_A1_radiance",
    ]
    coefficients = {}
    for j, name in enumerate(names):
        z_score = beta[j] / se[j] if se[j] > 0 else float("nan")
        coefficients[name] = {
            "beta": float(beta[j]),
            "se": float(se[j]),
            "odds_ratio": float(np.exp(beta[j])),
            "ci95_or": [
                float(np.exp(beta[j] - 1.96 * se[j])),
                float(np.exp(beta[j] + 1.96 * se[j])),
            ],
            "z": float(z_score),
            "p_two_sided": float(2.0 * norm.sf(abs(z_score))),
        }
    return {
        "n_matched_pairs": len(pair_ids),
        "converged": bool(fit.success),
        "negative_log_likelihood": float(fit.fun),
        "coefficients": coefficients,
        "model": "Conditional logistic likelihood on within-pair case-minus-control covariate differences; matching conditions out A1 granule, L1B source swath and broad radiance bin.",
    }


def main() -> None:
    with PAIR_CSV.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    with DETAIL_CSV.open(encoding="utf-8-sig", newline="") as stream:
        details = list(csv.DictReader(stream))
    cases = {int(r["matched_case_id"]): r for r in rows if r["case_control"] == "case"}
    controls = {
        int(r["matched_case_id"]): r for r in rows if r["case_control"] == "control"
    }
    ids = sorted(set(cases) & set(controls))
    if len(ids) != 452 or len(rows) != 904 or len(details) != 1808:
        raise RuntimeError("case/control/pixel row counts do not reconcile")

    outcomes = (
        "selected_clear",
        "selected_snow_ice_background_yes",
        "selected_ancillary_snow_map_yes",
        "selected_cloud_adjacency_yes",
    )
    matched_tests = {
        field: mcnemar(
            [cases[i][field] == "True" for i in ids],
            [controls[i][field] == "True" for i in ids],
        )
        for field in outcomes
    }
    within_tests = {}
    for group in ("case", "control"):
        group_rows = [r for r in rows if r["case_control"] == group]
        within_tests[group] = {}
        for selected, nearest in (
            ("selected_clear", "nearest_center_clear"),
            (
                "selected_snow_ice_background_yes",
                "nearest_center_snow_ice_background_yes",
            ),
            (
                "selected_ancillary_snow_map_yes",
                "nearest_center_ancillary_snow_map_yes",
            ),
            ("selected_cloud_adjacency_yes", "nearest_center_cloud_adjacency_yes"),
        ):
            within_tests[group][selected] = mcnemar(
                [r[selected] == "True" for r in group_rows],
                [r[nearest] == "True" for r in group_rows],
            )

    conditional = {
        "clear": conditional_logit(cases, controls, ids, "selected_clear"),
        "adjacency": conditional_logit(
            cases, controls, ids, "selected_cloud_adjacency_yes"
        ),
    }
    same_surface_ids = [
        i
        for i in ids
        if cases[i]["selected_surface_type"] == controls[i]["selected_surface_type"]
    ]
    same_surface = {
        "same_surface_pairs": len(same_surface_ids),
        "total_pairs": len(ids),
        "clear": mcnemar(
            [cases[i]["selected_clear"] == "True" for i in same_surface_ids],
            [controls[i]["selected_clear"] == "True" for i in same_surface_ids],
        ),
        "adjacency": mcnemar(
            [
                cases[i]["selected_cloud_adjacency_yes"] == "True"
                for i in same_surface_ids
            ],
            [
                controls[i]["selected_cloud_adjacency_yes"] == "True"
                for i in same_surface_ids
            ],
        ),
    }

    valid_ids = set()
    for sample_id in {r["sample_id"] for r in details}:
        point_rows = [r for r in details if r["sample_id"] == sample_id]
        if len(point_rows) == 2 and all(
            float(r["geolocation_distance_m"]) <= 750.0 for r in point_rows
        ):
            valid_ids.add(sample_id)
    valid_pairs = [
        i
        for i in ids
        if cases[i]["sample_id"] in valid_ids and controls[i]["sample_id"] in valid_ids
    ]
    strict_750m = {
        "sample_ids_with_both_pixel_matches_le_750m": len(valid_ids),
        "matched_case_control_pairs": len(valid_pairs),
        "clear": mcnemar(
            [cases[i]["selected_clear"] == "True" for i in valid_pairs],
            [controls[i]["selected_clear"] == "True" for i in valid_pairs],
        ),
        "adjacency": mcnemar(
            [cases[i]["selected_cloud_adjacency_yes"] == "True" for i in valid_pairs],
            [
                controls[i]["selected_cloud_adjacency_yes"] == "True"
                for i in valid_pairs
            ],
        ),
        "conditional_logit_clear": conditional_logit(
            cases, controls, valid_pairs, "selected_clear"
        ),
        "conditional_logit_adjacency": conditional_logit(
            cases, controls, valid_pairs, "selected_cloud_adjacency_yes"
        ),
    }

    stratified = {}
    for label, key_fn in (
        (
            "platform",
            lambda r: "NOAA20" if r["l1b_file"].startswith("VJ102DNB") else "SNPP",
        ),
        ("doy", lambda r: r["doy"]),
    ):
        groups = defaultdict(list)
        for i in ids:
            groups[key_fn(cases[i])].append(i)
        stratified[label] = {}
        for group, group_ids in sorted(groups.items()):
            stratified[label][group] = {
                "clear": mcnemar(
                    [cases[i]["selected_clear"] == "True" for i in group_ids],
                    [controls[i]["selected_clear"] == "True" for i in group_ids],
                ),
                "adjacency": mcnemar(
                    [
                        cases[i]["selected_cloud_adjacency_yes"] == "True"
                        for i in group_ids
                    ],
                    [
                        controls[i]["selected_cloud_adjacency_yes"] == "True"
                        for i in group_ids
                    ],
                ),
            }

    surface = {
        group: dict(
            Counter(
                r["selected_surface_type"] for r in rows if r["case_control"] == group
            )
        )
        for group in ("case", "control")
    }
    confidence = {
        group: dict(
            Counter(
                r["selected_cloud_confidence_code"]
                for r in rows
                if r["case_control"] == group
            )
        )
        for group in ("case", "control")
    }
    distance_summary = {}
    for pixel_kind in ("geometry_selected", "nearest_center"):
        distance_summary[pixel_kind] = {}
        for group in ("case", "control"):
            values = np.asarray(
                [
                    float(r["geolocation_distance_m"])
                    for r in details
                    if r["pixel_kind"] == pixel_kind and r["case_control"] == group
                ]
            )
            distance_summary[pixel_kind][group] = {
                "n": int(len(values)),
                "median_m": float(np.median(values)),
                "p95_m": float(np.quantile(values, 0.95)),
                "max_m": float(values.max()),
                "over_750m": int(np.sum(values > 750.0)),
            }

    acquisition = json.loads(ACQUISITION.read_text(encoding="utf-8"))
    base = json.loads(BASE_ANALYSIS.read_text(encoding="utf-8"))
    summary = {
        "period": "2026-10-17_to_2026-10-20",
        "cases": len(cases),
        "controls": len(controls),
        "acquired_cldmsk_files": len(acquisition.get("files", [])),
        "acquired_cldmsk_bytes": acquisition.get("verified_bytes"),
        "acquisition_status": acquisition.get("status"),
        "pixel_matches": len(details),
        "within_1km_pixel_matches": base["within_1km_geolocation_matches"],
        "integer_cloud_mask_decode_mismatches": base[
            "integer_cloud_mask_bit_decode_mismatches"
        ],
        "matched_tests": matched_tests,
        "conditional_logit_surface_adjusted": conditional,
        "same_surface_sensitivity": same_surface,
        "strict_750m_sensitivity": strict_750m,
        "platform_and_day_stratification": stratified,
        "within_sample_selected_vs_nearest_center": within_tests,
        "surface_type_distribution": surface,
        "cloud_confidence_distribution": confidence,
        "geolocation_distance_summary": distance_summary,
        "snow_flag_positive_counts": {
            "geometry_selected_snow_ice_yes": sum(
                r["snow_ice_background_yes"] == "True"
                for r in details
                if r["pixel_kind"] == "geometry_selected"
            ),
            "geometry_selected_ancillary_snow_yes": sum(
                r["ancillary_snow_map_yes"] == "True"
                for r in details
                if r["pixel_kind"] == "geometry_selected"
            ),
            "nearest_center_snow_ice_yes": sum(
                r["snow_ice_background_yes"] == "True"
                for r in details
                if r["pixel_kind"] == "nearest_center"
            ),
            "nearest_center_ancillary_snow_yes": sum(
                r["ancillary_snow_map_yes"] == "True"
                for r in details
                if r["pixel_kind"] == "nearest_center"
            ),
        },
        "interpretation": [
            "The public CLDMSK product is independent context, not the A1-declared VNP35_L2/VJ135_L2 input mask.",
            "The aggregate case/control clear and adjacency associations are not consistent across platform/day and weaken under same-surface-only matching.",
            "Within cases, the geometry-selected pixel is not significantly clearer or less cloud-adjacent than the nearest-centre alternative.",
            "No snow/ice or ancillary snow flags were positive in this 452-case/452-control sample.",
            "The MVCM Cloud_Mask bit fields used here do not provide a dust-specific flag; dust is not resolved by this analysis.",
        ],
    }
    JSON_OUT.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    clear_case = sum(
        r["selected_clear"] == "True" for r in rows if r["case_control"] == "case"
    )
    clear_control = sum(
        r["selected_clear"] == "True" for r in rows if r["case_control"] == "control"
    )
    adjacency_case = sum(
        r["selected_cloud_adjacency_yes"] == "True"
        for r in rows
        if r["case_control"] == "case"
    )
    adjacency_control = sum(
        r["selected_cloud_adjacency_yes"] == "True"
        for r in rows
        if r["case_control"] == "control"
    )
    lines = [
        "# Independent public CLDMSK comparison for the A1/L1B residual sample",
        "",
        "**Scope:** 17–20 October 2026; 452 geometry-fingerprinted tail cases and 452 matched controls; NOAA-20 and Suomi-NPP.",
        "",
        "## Acquisition and validation",
        "",
        f"- Public CLDMSK files downloaded and verified: {summary['acquired_cldmsk_files']}/13; {summary['acquired_cldmsk_bytes']:,} bytes ({summary['acquired_cldmsk_bytes'] / 1024**3:.3f} GiB).",
        f"- Pixel collocations: {len(details):,}/1,808, all within 1 km; decoded confidence matched Integer_Cloud_Mask with {base['integer_cloud_mask_bit_decode_mismatches']} mismatches.",
        f"- Geometry-selected pixel geolocation median/p95: cases {distance_summary['geometry_selected']['case']['median_m']:.1f}/{distance_summary['geometry_selected']['case']['p95_m']:.1f} m; controls {distance_summary['geometry_selected']['control']['median_m']:.1f}/{distance_summary['geometry_selected']['control']['p95_m']:.1f} m.",
        f"- A stricter 750 m two-pixel filter retains {strict_750m['matched_case_control_pairs']}/452 matched case-control pairs.",
        "",
        "## Product provenance and limitations",
        "",
        "- These are public Collection 2 CLDMSK_L2_VIIRS_SNPP and CLDMSK_L2_VIIRS_NOAA20 files, not the A1-declared VNP35_L2 / VJ135_L2 files.",
        "- Product metadata identifies MOD inputs (VNP02MOD/VNP03MOD or VJ102MOD/VJ103MOD), with SNPP product version 2.0.5 / LUT 3.1.0.58 and NOAA-20 version 2.0.4 / LUT 3.1.1.14.",
        "- The public CLDMSK mask is therefore an independent comparison layer. Same acquisition HHMM does not establish same cloud-mask algorithm, input lineage, or pixel selection.",
        "",
        "## Case-control findings",
        "",
        f"- Clear classification (cloud confidence >= probably clear): cases {clear_case}/452 ({clear_case / 452:.1%}); controls {clear_control}/452 ({clear_control / 452:.1%}). Exact matched McNemar OR {matched_tests['selected_clear']['matched_odds_ratio']:.2f}, p={matched_tests['selected_clear']['p_exact_two_sided']:.4f}.",
        f"- Cloud-adjacency flag: cases {adjacency_case}/452 ({adjacency_case / 452:.1%}); controls {adjacency_control}/452 ({adjacency_control / 452:.1%}). Exact matched OR {matched_tests['selected_cloud_adjacency_yes']['matched_odds_ratio']:.2f}, p={matched_tests['selected_cloud_adjacency_yes']['p_exact_two_sided']:.4f}.",
        f"- Conditional logistic model adjusted for surface class and log(1 + A1 radiance): clear OR {conditional['clear']['coefficients']['selected_clear']['odds_ratio']:.2f} (95% CI {conditional['clear']['coefficients']['selected_clear']['ci95_or'][0]:.2f}–{conditional['clear']['coefficients']['selected_clear']['ci95_or'][1]:.2f}), p={conditional['clear']['coefficients']['selected_clear']['p_two_sided']:.4f}; adjacency OR {conditional['adjacency']['coefficients']['selected_cloud_adjacency_yes']['odds_ratio']:.2f} (95% CI {conditional['adjacency']['coefficients']['selected_cloud_adjacency_yes']['ci95_or'][0]:.2f}–{conditional['adjacency']['coefficients']['selected_cloud_adjacency_yes']['ci95_or'][1]:.2f}), p={conditional['adjacency']['coefficients']['selected_cloud_adjacency_yes']['p_two_sided']:.4f}.",
        f"- Same-surface-only sensitivity retains {same_surface['same_surface_pairs']} pairs; clear p={same_surface['clear']['p_exact_two_sided']:.4f}, adjacency p={same_surface['adjacency']['p_exact_two_sided']:.4f}.",
        f"- 750 m sensitivity: {strict_750m['matched_case_control_pairs']} pairs; clear p={strict_750m['clear']['p_exact_two_sided']:.4f}, adjacency p={strict_750m['adjacency']['p_exact_two_sided']:.4f}.",
        "",
        "## Does the selected source pixel look clearer than the nearest-centre alternative?",
        "",
        f"- Among cases, selected-vs-nearest-centre clear flag: {within_tests['case']['selected_clear']['case_yes_control_no']} vs {within_tests['case']['selected_clear']['case_no_control_yes']} discordant pairs; p={within_tests['case']['selected_clear']['p_exact_two_sided']:.4f}.",
        f"- Among cases, selected-vs-nearest-centre adjacency flag: {within_tests['case']['selected_cloud_adjacency_yes']['case_yes_control_no']} vs {within_tests['case']['selected_cloud_adjacency_yes']['case_no_control_yes']}; p={within_tests['case']['selected_cloud_adjacency_yes']['p_exact_two_sided']:.4f}.",
        "- These within-cell comparisons do not show that the geometry-selected pixel is systematically clearer or less adjacent than the nearest-centre alternative.",
        "",
        "## Snow and dust",
        "",
        "- Snow/ice background and ancillary snow-map flags were positive in 0/904 geometry-selected pixels across cases and controls. This is a sample-specific result from this independent CLDMSK product; it does not replace the 29-month IMS/MOD10A1F snow analysis.",
        "- The MVCM Cloud_Mask bit fields used here do not provide a dust-specific flag. NOAA VIIRS Aerosol Detection EDR provides daytime aerosol/dust context, not a same-time mask for these nighttime DNB observations. Dust is therefore not resolved by this comparison.",
        "",
        "## Interpretation",
        "",
        "There is an aggregate association between the tail-case locations and clearer / less cloud-adjacent CLDMSK conditions. However, the association is not consistent across individual platforms and days, and it weakens in the same-surface-only sensitivity. Most importantly, the public mask does not distinguish the geometry-selected pixel from the nearest-centre alternative within the same case cell. This is not evidence that cloud screening caused the L2G source-pixel choice.",
        "",
        "The original A1-declared VNP35_L2 / VJ135_L2 mask files and NPP_PTDN pointer intermediates remain unresolved. No substitute is treated as equivalent, no correction factor was applied, and no production data were changed.",
        "",
        "## Reproducibility outputs",
        "",
        f"- Sensitivity JSON: {JSON_OUT.relative_to(ROOT)}",
        f"- Pixel detail CSV: {DETAIL_CSV.relative_to(ROOT)}",
        f"- Case-control pair CSV: {PAIR_CSV.relative_to(ROOT)}",
        "",
        "## Documentation references",
        "",
        "- NASA VIIRS/MODIS Cloud Mask (MVCM) User Guide, September 2025: https://ladsweb.modaps.eosdis.nasa.gov/archive/Document%20Archive/Science%20Data%20Product%20Documentation/MVCM_User_Guide_Sep_2025.pdf",
        "- NASA Black Marble User Guide, Collection 2: https://viirsland.gsfc.nasa.gov/PDF/BlackMarbleUserGuide_v2.0_2024.pdf",
        "- NOAA VIIRS Aerosol Detection EDR Quick Guide: https://www.ospo.noaa.gov/resources/documents/jpss/VIIRS_Aerosol_Detection_EDR_Quick_Guide.pdf",
        "",
    ]
    MD_OUT.write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {
                "json": str(JSON_OUT),
                "markdown": str(MD_OUT),
                "matched_pairs": len(ids),
                "same_surface_pairs": len(same_surface_ids),
                "strict_750m_pairs": len(valid_pairs),
                "clear_or_adjusted": conditional["clear"]["coefficients"][
                    "selected_clear"
                ]["odds_ratio"],
                "adjacency_or_adjusted": conditional["adjacency"]["coefficients"][
                    "selected_cloud_adjacency_yes"
                ]["odds_ratio"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
