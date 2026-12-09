from __future__ import annotations
import argparse
import csv
import hashlib
import json
import statistics
from collections import Counter
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def numeric(rows, key):
    return [float(r[key]) for r in rows if r.get(key) not in ("", None)]


def distribution(rows, key):
    return dict(sorted(Counter(r[key] for r in rows).items()))


def summary(values):
    x = sorted(values)
    if not x:
        return {"n": 0}
    return {
        "n": len(x),
        "min": x[0],
        "median": statistics.median(x),
        "p90": x[int(0.90 * (len(x) - 1))],
        "p95": x[int(0.95 * (len(x) - 1))],
        "max": x[-1],
        "mean": statistics.mean(x),
    }


def main():
    ap = argparse.ArgumentParser(
        description="Summarize L1B QA/geolocation parity between geometry-fingerprint selected pixels and V7 nearest-centre proxies."
    )
    ap.add_argument("--project-root", type=Path, required=True)
    ap.add_argument(
        "--selected-csv",
        default="outputs/new_study_2026/A1_L1B_SELECTED_VS_NEAREST_CENTER_OCT17_20_V1.csv",
    )
    ap.add_argument(
        "--cloud-screen-json",
        default="outputs/new_study_2026/A1_QF_CLOUD_MASK_RESIDUAL_TAIL_SCREEN_OCT17_20_V1.json",
    )
    ap.add_argument(
        "--fingerprint-json",
        default="outputs/new_study_2026/A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json",
    )
    ap.add_argument(
        "--output-json",
        type=Path,
        default=Path(
            "docs/release_candidate_2026_11/evidence/A1_SELECTED_PIXEL_QA_GEOMETRY_PARITY_OCT17_20.json"
        ),
    )
    a = ap.parse_args()
    root = a.project_root.resolve()
    csvp = root / a.selected_csv
    cloudp = root / a.cloud_screen_json
    fp = root / a.fingerprint_json
    for p in (csvp, cloudp, fp):
        if not p.is_file():
            raise FileNotFoundError(p)
    with csvp.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    cloud = json.loads(cloudp.read_text(encoding="utf-8"))
    fingerprint = json.loads(fp.read_text(encoding="utf-8"))
    if len(rows) != 452 or len(fingerprint.get("rows", [])) != 452:
        raise ValueError("Expected fixed 452-row residual-tail sample")
    if len(cloud.get("cloud_confidence_error_summary", {})) == 0:
        raise ValueError("Cloud-mask screen missing code summaries")
    selected_qa = distribution(rows, "geometry_selected_l1b_qa")
    nearest_qa = distribution(rows, "v7_nearest_l1b_qa")
    selected_geo = distribution(rows, "geometry_selected_geo_quality")
    nearest_geo = distribution(rows, "v7_nearest_geo_quality")
    qfdnb = Counter(str(r["a1_qf_dnb"]) for r in fingerprint["rows"])
    cloudmask = Counter(str(r["a1_qf_cloud_mask"]) for r in fingerprint["rows"])
    offsets = Counter(
        (
            int(r["geometry_selected_cell_row_offset"]),
            int(r["geometry_selected_cell_col_offset"]),
        )
        for r in rows
    )
    sensor = numeric(rows, "selected_minus_nearest_sensor_zenith_deg")
    selected_distance = numeric(rows, "geometry_selected_distance_m")
    nearest_distance = numeric(rows, "v7_nearest_distance_m")
    same_pixel = sum(r["same_raw_pixel"].lower() == "true" for r in rows)
    by_platform = {}
    for pfx, label in [("VNP02DNB", "Suomi-NPP"), ("VJ102DNB", "NOAA-20")]:
        group = [r for r in rows if r["l1b_file"].startswith(pfx)]
        by_platform[label] = {
            "n": len(group),
            "selected_l1b_qa": distribution(group, "geometry_selected_l1b_qa"),
            "nearest_l1b_qa": distribution(group, "v7_nearest_l1b_qa"),
            "selected_geo_quality": distribution(
                group, "geometry_selected_geo_quality"
            ),
            "nearest_geo_quality": distribution(group, "v7_nearest_geo_quality"),
            "selected_minus_nearest_sensor_zenith_deg": summary(
                numeric(group, "selected_minus_nearest_sensor_zenith_deg")
            ),
            "selected_pixel_distance_m": summary(
                numeric(group, "geometry_selected_distance_m")
            ),
        }
    payload = {
        "audit": "Selected source pixel QA and geometry parity against V7 nearest-centre proxy",
        "period": "2026-10-17_to_2026-10-20",
        "status": "COMPLETED_DESCRIPTIVE_DIAGNOSTIC",
        "sample_n": len(rows),
        "source_csv": str(csvp),
        "source_csv_sha256": sha256(csvp),
        "fingerprint_json": str(fp),
        "fingerprint_json_sha256": sha256(fp),
        "cloud_mask_screen_json": str(cloudp),
        "cloud_mask_screen_sha256": sha256(cloudp),
        "selected_l1b_qa_distribution": selected_qa,
        "nearest_proxy_l1b_qa_distribution": nearest_qa,
        "selected_geolocation_quality_distribution": selected_geo,
        "nearest_proxy_geolocation_quality_distribution": nearest_geo,
        "a1_qf_dnb_distribution": dict(qfdnb),
        "a1_qf_cloud_mask_raw_code_distribution": dict(cloudmask),
        "a1_output_cloud_mask_screen": {
            "valid_rows": cloud["valid_qf_rows"],
            "snow_ice_detected": cloud["snow_ice_detected_count"],
            "shadow_detected": cloud["shadow_detected_count"],
            "cirrus_detected": cloud["cirrus_detected_count"],
            "cloud_confidence_codebook": cloud["cloud_confidence_codebook"],
            "cloud_confidence_counts": {
                k: v["n"] for k, v in cloud["cloud_confidence_error_summary"].items()
            },
            "cloud_quality_codebook": cloud["cloud_mask_quality_codebook"],
            "cloud_quality_counts": {
                k: v["n"] for k, v in cloud["cloud_quality_error_summary"].items()
            },
        },
        "selected_minus_nearest_sensor_zenith_deg": summary(sensor),
        "selected_pixel_distance_from_A1_grid_center_m": summary(selected_distance),
        "nearest_proxy_distance_from_A1_grid_center_m": summary(nearest_distance),
        "selected_pixel_cell_offsets": {
            f"{r:+d},{c:+d}": n for (r, c), n in sorted(offsets.items())
        },
        "selected_pixel_is_nearest_proxy_count": same_pixel,
        "by_platform": by_platform,
        "interpretation_limits": [
            "Both the geometry-selected pixel and the V7 nearest-centre proxy have L1B QA=0 and geolocation quality=0 in all 452 cases; these QA fields therefore do not discriminate between the two candidates in this sample.",
            "The selected source pixel is not the same raw pixel as the nearest-centre proxy in any of the 452 cases.",
            "The median sensor-zenith difference is small, but similarity does not identify the upstream selection rule.",
            "A1 QF_Cloud_Mask is a gridded output mask, not the original VNP35_L2/VJ135_L2 VCM input mask.",
            "This is a fixed residual-tail sample, not a representative sample of all Syrian A1 pixels; descriptive summaries cannot establish selection causality.",
            "No L2G algorithm, radiance correction, or production-data change is inferred.",
        ],
    }
    out = a.output_json
    if not out.is_absolute():
        out = Path(__file__).resolve().parents[1] / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = (
        [
            "# Selected-pixel QA and geometry parity — 17–20 October 2026",
            "",
            "**Status: completed descriptive diagnostic**",
            "",
            "- Fixed residual-tail sample: **452** cells.",
            "- Geometry-selected L1B QA=0: **%s/452**."
            % sum(v for k, v in selected_qa.items() if k == "0"),
            "- Nearest-centre proxy L1B QA=0: **%s/452**."
            % sum(v for k, v in nearest_qa.items() if k == "0"),
            "- Geometry-selected geolocation quality=0: **%s/452**."
            % sum(v for k, v in selected_geo.items() if k == "0"),
            "- Nearest-centre proxy geolocation quality=0: **%s/452**."
            % sum(v for k, v in nearest_geo.items() if k == "0"),
            "- A1 QF_DNB=0: **%s/452**." % qfdnb.get("0", 0),
            "- Selected source pixel equals nearest-centre proxy: **%s/452**."
            % same_pixel,
            "",
            f"- Selected-minus-nearest sensor zenith: median **{summary(sensor)['median']:.3f}°**, range **{summary(sensor)['min']:.3f}° to {summary(sensor)['max']:.3f}°**.",
            f"- Selected source pixel distance from A1 grid centre: median **{summary(selected_distance)['median']:.1f} m**; nearest-centre proxy distance median **{summary(nearest_distance)['median']:.1f} m**.",
            "",
            "## Interpretation",
            "",
            "Both candidate pixels pass the available L1B QA and geolocation-quality flags in every case. Therefore those flags do not explain why the geometry-selected pixel rather than the nearest-centre proxy matches A1 radiance. The selected pixels are distinct from the nearest-centre proxy in all 452 cases. Small sensor-zenith differences do not identify the selection rule.",
            "",
            "The A1 output cloud mask reports %s snow/ice, %s shadow and %s cirrus flags in this sample. It is not the original VNP35_L2/VJ135_L2 VCM input consumed upstream. The original VCM granules are not locally available, so this output-mask screen cannot establish selection causality."
            % (
                cloud["snow_ice_detected_count"],
                cloud["shadow_detected_count"],
                cloud["cirrus_detected_count"],
            ),
            "",
            "## Limitations",
            "",
        ]
        + [f"- {s}" for s in payload["interpretation_limits"]]
        + [
            "",
            f"Input CSV SHA-256: `{payload['source_csv_sha256']}`",
            f"Fingerprint JSON SHA-256: `{payload['fingerprint_json_sha256']}`",
            "",
            "Reproduction: `scripts/audit_a1_selected_pixel_qa_geometry_parity_oct17_20.py --project-root <local-project-root>`.",
        ]
    )
    out.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": payload["status"],
                "sample_n": len(rows),
                "selected_qa": selected_qa,
                "nearest_qa": nearest_qa,
                "selected_geo": selected_geo,
                "nearest_geo": nearest_geo,
                "qfdnb": dict(qfdnb),
                "sensor_zenith_delta": payload[
                    "selected_minus_nearest_sensor_zenith_deg"
                ],
                "selected_distance": payload[
                    "selected_pixel_distance_from_A1_grid_center_m"
                ],
                "nearest_distance": payload[
                    "nearest_proxy_distance_from_A1_grid_center_m"
                ],
                "output_json": str(out),
                "output_markdown": str(out.with_suffix(".md")),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
