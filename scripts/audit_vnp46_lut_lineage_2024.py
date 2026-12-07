from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

import h5py

ROOT = Path(__file__).resolve().parents[1]
BM_DIR = ROOT / "data" / "raw" / "calibration" / "vnp46a1_vnp46a2_event_samples_2024"
L1B_DIR = ROOT / "data" / "raw" / "calibration" / "vnp02dnb_l1b_event_inputs_2024"
OUT_DIR = ROOT / "data" / "readiness" / "project_closure_2026_11"
KNOWN_ISSUE_LUT = "v3.1.0.35_20240809"
LATER_LUT = "v3.1.0.36_20240913"


def decode(value):
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if hasattr(value, "tolist"):
        return decode(value.tolist())
    if isinstance(value, list):
        return ",".join(decode(x) for x in value)
    return str(value)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_hdf5_attrs(path: Path):
    with h5py.File(path, "r") as h:
        return {k: decode(v) for k, v in h.attrs.items()}


def iso_from_doy(text: str):
    m = re.search(r"\.A(\d{4})(\d{3})\.", text)
    if not m:
        return None
    return datetime.strptime(m.group(1) + m.group(2), "%Y%j").date().isoformat()


def main():
    json_path = OUT_DIR / "vnp46_l1b_lut_lineage_sample_audit_2026_12_05.json"
    csv_path = OUT_DIR / "vnp46_l1b_lut_lineage_sample_audit_2026_12_05.csv"
    existing = [path for path in (json_path, csv_path) if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing LUT lineage evidence: "
            + ", ".join(str(path) for path in existing)
        )
    l1b_lookup = {}
    l1b_rows = []
    for path in sorted(L1B_DIR.glob("VNP02DNB.*.nc")):
        attrs = read_hdf5_attrs(path)
        source = attrs.get("source", "")
        lut_names = [
            token.strip()
            for token in source.split(",")
            if token.strip().startswith("VIIRS_NPP_") and "LUT" in token
        ]
        versions = sorted(
            set(re.findall(r"v\d+\.\d+\.\d+\.\d+_\d{8}", " ".join(lut_names)))
        )
        row = {
            "file": path.name,
            "date": iso_from_doy(path.name),
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
            "pge_name": attrs.get("PGE_Name"),
            "pge_version": attrs.get("PGEVersion"),
            "algorithm_version": attrs.get("AlgorithmVersion"),
            "processing_version": attrs.get("processing_version"),
            "pge_start_time": attrs.get("PGE_StartTime"),
            "pge_end_time": attrs.get("PGE_EndTime"),
            "lut_names": lut_names,
            "lut_versions": versions,
            "contains_known_issue_lut_v3_1_0_35_20240809": any(
                KNOWN_ISSUE_LUT in x for x in lut_names
            ),
            "contains_later_lut_v3_1_0_36_20240913": any(
                LATER_LUT in x for x in lut_names
            ),
        }
        l1b_lookup[path.name] = row
        l1b_rows.append(row)

    bm_lookup = {}
    bm_rows = []
    for path in sorted(BM_DIR.glob("VNP46A*.h5")):
        attrs = read_hdf5_attrs(path)
        product = path.name.split(".")[0]
        pointer = attrs.get("InputPointer", "")
        pointers = [x.strip() for x in pointer.split(",") if x.strip()]
        if product == "VNP46A1":
            l1b_ids = [x for x in pointers if x.startswith("VNP02DNB.")]
            a1_ids = []
        else:
            l1b_ids = []
            a1_ids = [x for x in pointers if x.startswith("VNP46A1.")]
        matched_l1b = [l1b_lookup[x] for x in l1b_ids if x in l1b_lookup]
        matched_a1 = [
            x for x in a1_ids if any(p.name == x for p in BM_DIR.glob("VNP46A1.*.h5"))
        ]
        lut_names = sorted({name for row in matched_l1b for name in row["lut_names"]})
        versions = sorted({v for row in matched_l1b for v in row["lut_versions"]})
        row = {
            "file": path.name,
            "product": product,
            "date": iso_from_doy(path.name),
            "tile": re.search(r"\.(h\d{2}v\d{2})\.", path.name).group(1)
            if re.search(r"\.(h\d{2}v\d{2})\.", path.name)
            else None,
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
            "pge_name": attrs.get("PGE_Name"),
            "pge_version": attrs.get("PGEVersion"),
            "algorithm_version": attrs.get("AlgorithmVersion"),
            "pge_start_time": attrs.get("PGE_StartTime"),
            "pge_end_time": attrs.get("PGE_EndTime"),
            "inputpointer_item_count": len(pointers),
            "vnp02dnb_input_count": len(l1b_ids),
            "vnp02dnb_input_ids": l1b_ids,
            "vnp02dnb_inputs_downloaded": len(matched_l1b),
            "vnp02dnb_matched_input_ids": [x for x in l1b_ids if x in l1b_lookup],
            "vnp02dnb_inputs_not_downloaded": [
                x for x in l1b_ids if x not in l1b_lookup
            ],
            "vnp46a1_input_count": len(a1_ids),
            "vnp46a1_input_ids": a1_ids,
            "vnp46a1_inputs_present_locally": matched_a1,
            "l1b_lut_names_from_downloaded_inputs": lut_names,
            "l1b_lut_versions_from_downloaded_inputs": versions,
            "contains_known_issue_lut_v3_1_0_35_20240809": any(
                KNOWN_ISSUE_LUT in x for x in lut_names
            ),
            "contains_later_lut_v3_1_0_36_20240913": any(
                LATER_LUT in x for x in lut_names
            ),
        }
        bm_lookup[path.name] = row
        bm_rows.append(row)

    # Resolve VNP46A2 -> VNP46A1 -> VNP02DNB LUT provenance where the daily A1 input is in this sample.
    for row in bm_rows:
        if row["product"] == "VNP46A2":
            linked_a1 = [
                bm_lookup[x] for x in row.get("vnp46a1_input_ids", []) if x in bm_lookup
            ]
            row["vnp46a1_inputs_linked_locally"] = [x["file"] for x in linked_a1]
            row["vnp46a1_l1b_lut_versions_via_inputpointer"] = sorted(
                {
                    v
                    for x in linked_a1
                    for v in x.get("l1b_lut_versions_from_downloaded_inputs", [])
                }
            )
            row["vnp46a1_l1b_known_issue_lut_via_inputpointer"] = any(
                x.get("contains_known_issue_lut_v3_1_0_35_20240809") for x in linked_a1
            )
            row["vnp46a1_l1b_later_lut_via_inputpointer"] = any(
                x.get("contains_later_lut_v3_1_0_36_20240913") for x in linked_a1
            )

    report = {
        "audit_scope": "Sample-based direct provenance audit from VNP46A1/A2 InputPointer to VNP02DNB L1B source LUT filenames",
        "known_issue": {
            "source": "NASA LDOPE known issue 871",
            "issue_date": "2024-10-10",
            "known_issue_lut": KNOWN_ISSUE_LUT,
            "affected_vnp46a1_window": ["2024-08-13", "2024-09-28"],
            "affected_vnp46a2_window": ["2024-08-13", "2024-10-05"],
            "issue_disposition_publicly_visible": "Note; issue page says VCST would deliver a new LUT and reprocess affected days; no public closure confirmation was identified in this audit.",
        },
        "pge554_pcr_24_016": {
            "date": "2024-11-20",
            "pge_version": "2.0.14",
            "effective_date": "2024-11-19",
            "change_scope": "Metadata attributes and units only (e.g. Moon_Phase_Angle valid_min, DNB_At_Sensor_Radiance scale_factor, QA flag units, UTC_Time, latitude/longitude attributes).",
            "reprocessing_statement": "No reprocessing is to be done with this version of PGE554 in any collection.",
            "implication": "PGE554 2.0.14 in sampled VNP46A1 files does not establish that the calibration LUT anomaly was corrected or that affected dates were reprocessed.",
        },
        "sample_counts": {
            "vnp46a1_a2_files": len(bm_rows),
            "vnp02dnb_l1b_files": len(l1b_rows),
            "l1b_source_lut_files_extracted": sum(
                len(x["lut_names"]) for x in l1b_rows
            ),
        },
        "vnp46a1_a2_samples": bm_rows,
        "vnp02dnb_l1b_samples": l1b_rows,
        "observed_lut_regimes": {
            "known_issue_lut_v3_1_0_35_20240809": [
                x["file"]
                for x in l1b_rows
                if x["contains_known_issue_lut_v3_1_0_35_20240809"]
            ],
            "later_lut_v3_1_0_36_20240913": [
                x["file"]
                for x in l1b_rows
                if x["contains_later_lut_v3_1_0_36_20240913"]
            ],
        },
        "interpretation": [
            "The 2024-08-13 VNP02DNB sample references static, RSB dynamic and common LUT v3.1.0.35_20240809, which is the version named in NASA LDOPE issue 871; its DNB and straylight dynamic LUTs are v3.1.0.37_20240709.",
            "The 2024-09-13, 2024-09-28, 2024-10-05 and 2024-10-11 VNP02DNB samples reference LUT v3.1.0.36_20240913 across the extracted LUT families.",
            "The 2024-08-13 L1B file was produced on 2024-11-22 but still names v3.1.0.35_20240809 in its source metadata. A post-issue production timestamp therefore does not prove that the corrected LUT was used.",
            "The later v3.1.0.36_20240913 LUT is different from the issue version, but this audit found no authoritative NASA statement identifying it as the corrected LUT for issue 871.",
            "NASA PCR VNP 24-016 (2024-11-20) documents PGE554 2.0.14 metadata/attribute revisions only, effective 2024-11-19, and explicitly says no reprocessing is to be done with this version in any collection; therefore PGEVersion 2.0.14 does not prove corrected-LUT provenance or reprocessing of the sampled historical dates.",
            "Only selected L1B inputs were downloaded and inspected. This is direct sample provenance, not full coverage of all 92 VNP46A1 and 104 VNP46A2 InputPointer references.",
        ],
        "gate_disposition": "OPEN_NOT_CONFIRMED",
        "no_production_outputs_modified": True,
        "no_license_terms_accepted": True,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUT_DIR / "vnp46_l1b_lut_lineage_sample_audit_2026_12_05.json"
    csv_path = OUT_DIR / "vnp46_l1b_lut_lineage_sample_audit_2026_12_05.csv"
    with json_path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    rows = []
    for x in l1b_rows:
        rows.append(
            {
                "l1b_file": x["file"],
                "date": x["date"],
                "pge_version": x["pge_version"],
                "algorithm_version": x["algorithm_version"],
                "processing_version": x["processing_version"],
                "lut_versions": ";".join(x["lut_versions"]),
                "contains_known_issue_lut": x[
                    "contains_known_issue_lut_v3_1_0_35_20240809"
                ],
                "contains_later_lut": x["contains_later_lut_v3_1_0_36_20240913"],
                "sha256": x["sha256"],
            }
        )
    with csv_path.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(
        json.dumps(
            {
                "vnp46_files": len(bm_rows),
                "l1b_files": len(l1b_rows),
                "known_issue_lut_files": report["observed_lut_regimes"][
                    "known_issue_lut_v3_1_0_35_20240809"
                ],
                "later_lut_files": report["observed_lut_regimes"][
                    "later_lut_v3_1_0_36_20240913"
                ],
                "gate": report["gate_disposition"],
                "json": str(json_path.relative_to(ROOT)),
                "csv": str(csv_path.relative_to(ROOT)),
            },
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
