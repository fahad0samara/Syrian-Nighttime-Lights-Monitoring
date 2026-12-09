"""Independent integrity and metadata verification for Oct 17-20 upstream MOD geolocation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import h5py

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/raw/new_study_2026/upstream_cloudmask_inputs"
MANIFEST = BASE / "A1_CLOUDMASK_MOD_GEO_ACQUISITION_MANIFEST_OCT17_20.json"
OUT = ROOT / "outputs/new_study_2026"
REQUIRED_DATASETS = (
    "geolocation_data/latitude",
    "geolocation_data/longitude",
    "geolocation_data/quality_flag",
    "geolocation_data/land_water_mask",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode(value: object) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    mappings = manifest["source_swath_mappings"]
    expected_by_file = {row["mod_geolocation_file"]: row for row in mappings}
    geolocation_rows = [
        row for row in manifest["files"] if row["role"] == "mod_geolocation"
    ]
    records = []
    errors = []

    for row in geolocation_rows:
        path = BASE / row["product"] / row["year"] / row["doy"] / row["file"]
        item = {
            "file": row["file"],
            "product": row["product"],
            "expected_bytes": int(row["bytes"]),
            "exists": path.is_file(),
        }
        if not path.is_file():
            errors.append({"file": row["file"], "error": "FILE_MISSING"})
            records.append(item)
            continue
        item["actual_bytes"] = path.stat().st_size
        item["sha256"] = sha256(path)
        item["sha256_matches_manifest"] = item["sha256"] == row.get("sha256")
        item["size_matches_manifest"] = item["actual_bytes"] == item["expected_bytes"]
        try:
            with h5py.File(path, "r") as h5:
                item["hdf5_open_ok"] = True
                item["root_objects"] = list(h5.keys())
                item["short_name"] = decode(h5.attrs.get("ShortName", ""))
                item["platform"] = decode(h5.attrs.get("platform", ""))
                item["pge_version"] = decode(h5.attrs.get("PGEVersion", ""))
                item["processing_version"] = decode(
                    h5.attrs.get("processing_version", "")
                )
                item["time_coverage_start"] = decode(
                    h5.attrs.get("time_coverage_start", "")
                )
                item["time_coverage_end"] = decode(
                    h5.attrs.get("time_coverage_end", "")
                )
                item["source"] = decode(h5.attrs.get("source", ""))
                item["dataset_shapes"] = {}
                for name in REQUIRED_DATASETS:
                    if name not in h5:
                        raise RuntimeError(f"required dataset missing: {name}")
                    item["dataset_shapes"][name] = list(h5[name].shape)
                item["all_required_shapes_equal"] = (
                    len({tuple(shape) for shape in item["dataset_shapes"].values()})
                    == 1
                )
        except Exception as exc:
            item["hdf5_open_ok"] = False
            item["hdf5_error"] = str(exc)
        mapping = expected_by_file.get(row["file"])
        item["source_swath_mapping_found"] = mapping is not None
        if mapping:
            expected_product = mapping["dnb_geolocation"].replace("DNB", "MOD", 1)
            item["dnb_mod_filename_pair_matches"] = expected_product == row["file"]
        records.append(item)
        if not all(
            item.get(k) is True
            for k in (
                "sha256_matches_manifest",
                "size_matches_manifest",
                "hdf5_open_ok",
                "all_required_shapes_equal",
                "source_swath_mapping_found",
                "dnb_mod_filename_pair_matches",
            )
        ):
            errors.append({"file": row["file"], "error": "VERIFICATION_CHECK_FAILED"})

    partials = [p.relative_to(ROOT).as_posix() for p in BASE.rglob("*.part")]
    summary = {
        "status": "PASS"
        if not errors and len(records) == 17 and not partials
        else "FAIL",
        "expected_geolocation_files": 17,
        "verified_geolocation_files": sum(
            all(
                item.get(k) is True
                for k in (
                    "sha256_matches_manifest",
                    "size_matches_manifest",
                    "hdf5_open_ok",
                    "all_required_shapes_equal",
                    "source_swath_mapping_found",
                    "dnb_mod_filename_pair_matches",
                )
            )
            for item in records
        ),
        "total_bytes": sum(item.get("actual_bytes", 0) for item in records),
        "products": {
            product: sum(item["product"] == product for item in records)
            for product in sorted({item["product"] for item in records})
        },
        "platforms": sorted({item.get("platform", "") for item in records}),
        "pge_versions": sorted({item.get("pge_version", "") for item in records}),
        "processing_versions": sorted(
            {item.get("processing_version", "") for item in records}
        ),
        "partial_files": partials,
        "errors": errors,
    }
    result = {"summary": summary, "files": records}
    json_path = OUT / "A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.json"
    json_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    md = [
        "# A1 upstream geolocation verification — 17–20 October 2026",
        "",
        f"- Status: **{summary['status']}**",
        f"- Verified: **{summary['verified_geolocation_files']}/17**",
        f"- Total bytes: **{summary['total_bytes']:,}**",
        f"- Products: {summary['products']}",
        f"- Platforms: {summary['platforms']}",
        f"- PGE versions: {summary['pge_versions']}",
        f"- Processing versions: {summary['processing_versions']}",
        f"- Partial files: **{len(partials)}**",
        "",
        "This verifies geolocation file integrity, required array presence, metadata, and the DNB-to-MOD granule filename crosswalk. It does not verify or replace the 17 upstream VCM cloud-mask files.",
        "",
    ]
    (OUT / "A1_UPSTREAM_GEOLOCATION_VERIFICATION_OCT17_20_V1.md").write_text(
        "\n".join(md), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
