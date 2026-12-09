from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import h5py


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_pointer(value: object) -> list[str]:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return [item.rsplit("/", 1)[-1] for item in str(value).split(":") if item]


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Independently verify that each geometry-fingerprinted A1 Granule index "
            "addresses the exact source GEO filename in that A1 file's InputPointer_DNB."
        )
    )
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument(
        "--fingerprint-json",
        default="outputs/new_study_2026/A1_L1B_SOURCE_GEOMETRY_FINGERPRINT_OCT17_20_V1.json",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=Path(
            "docs/release_candidate_2026_11/evidence/"
            "A1_GRANULE_INDEX_DNB_POINTER_VALIDATION_OCT17_20.json"
        ),
    )
    args = parser.parse_args()

    root = args.project_root.resolve()
    fingerprint_path = root / args.fingerprint_json
    a1_root = root / "data/raw/new_study_2026/upstream_a1_daily"
    if not fingerprint_path.is_file():
        raise FileNotFoundError(f"Fingerprint JSON not found: {fingerprint_path}")
    if not a1_root.is_dir():
        raise FileNotFoundError(f"A1 input directory not found: {a1_root}")

    fingerprint = json.loads(fingerprint_path.read_text(encoding="utf-8"))
    rows = fingerprint.get("rows", [])
    if not rows:
        raise ValueError("Fingerprint JSON contains no rows")

    a1_cache: dict[Path, tuple[list[str], str]] = {}
    checks: list[dict[str, object]] = []
    for row in rows:
        a1_name = str(row["a1_file"])
        geo_name = str(row["geo_file"])
        index = int(row["granule_index"])
        hits = list(a1_root.rglob(a1_name))
        if len(hits) != 1:
            checks.append(
                {
                    "a1_file": a1_name,
                    "geo_file": geo_name,
                    "granule_index": index,
                    "status": "A1_FILE_NOT_UNIQUE",
                    "a1_match_count": len(hits),
                }
            )
            continue
        a1_path = hits[0]
        if a1_path not in a1_cache:
            with h5py.File(a1_path, "r") as hdf:
                pointers = decode_pointer(hdf.attrs.get("InputPointer_DNB", b""))
            a1_cache[a1_path] = (pointers, sha256(a1_path))
        pointers, _ = a1_cache[a1_path]
        indexed_name = pointers[index] if 0 <= index < len(pointers) else None
        checks.append(
            {
                "a1_file": a1_name,
                "geo_file": geo_name,
                "granule_index": index,
                "pointer_count": len(pointers),
                "pointer_at_index": indexed_name,
                "status": "EXACT_MATCH" if indexed_name == geo_name else "MISMATCH",
            }
        )

    exact = sum(item["status"] == "EXACT_MATCH" for item in checks)
    mismatches = [item for item in checks if item["status"] != "EXACT_MATCH"]
    payload = {
        "audit": "A1 Granule index to InputPointer_DNB exact filename validation",
        "period": "2026-10-17_to_2026-10-20",
        "status": "PASS"
        if not mismatches and exact == len(rows)
        else "REVIEW_REQUIRED",
        "method": (
            "For each row in the independent 452-cell geometry-fingerprint result, "
            "reopen the referenced A1 HDF5 granule and compare its stored Granule "
            "index with the exact basename at that zero-based position in the same "
            "granule's InputPointer_DNB attribute. No UTC-nearest-time inference is used."
        ),
        "fingerprint_rows": len(rows),
        "unique_a1_files_opened": len(a1_cache),
        "exact_pointer_index_matches": exact,
        "mismatches_or_missing_inputs": len(mismatches),
        "fingerprint_json": str(fingerprint_path),
        "fingerprint_json_sha256": sha256(fingerprint_path),
        "a1_input_sha256": {
            path.name: digest for path, (_, digest) in sorted(a1_cache.items())
        },
        "mismatch_examples": mismatches[:20],
        "checks": checks,
        "interpretation_limits": [
            "This verifies the exact A1 Granule-index to InputPointer_DNB filename relationship for the fixed 452-row geometry-fingerprint sample.",
            "It does not prove why the upstream L2G processor selected that source swath or which within-swath pixel-selection rule it used.",
            "It does not validate the separate InputPointer_L2G_DNB, InputPointer_L2G_PNTR, or InputPointer_CM intermediate lineage.",
            "The October 1-8 UTC_Time versus InputPointer_L2G_DNB nearest-HHMM comparison is a different diagnostic: it uses a different pointer attribute and compares pixel-time medians with filename acquisition tokens. It must not be used to overturn this direct index check or to infer the L2G selection algorithm.",
        ],
    }
    output = args.output_json
    if not output.is_absolute():
        output = Path(__file__).resolve().parents[1] / output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    markdown = [
        "# A1 Granule index to DNB pointer validation — 17–20 October 2026",
        "",
        f"**Status: {payload['status']}**",
        "",
        f"- Geometry-fingerprint rows checked: **{len(rows)}**.",
        f"- Unique A1 granules opened: **{len(a1_cache)}**.",
        f"- Exact `Granule[index]` → `InputPointer_DNB[index]` basename matches: **{exact}/{len(rows)}**.",
        f"- Mismatches or missing inputs: **{len(mismatches)}**.",
        "",
        "The check reopens each A1 HDF5 granule and verifies the exact filename at the recorded zero-based `granule_index`. It does not infer pointer identity from acquisition-time proximity.",
        "",
        "## Interpretation limits",
        *[f"- {item}" for item in payload["interpretation_limits"]],
        "",
        f"Fingerprint JSON SHA-256: `{payload['fingerprint_json_sha256']}`",
        "",
        "Reproduction: `scripts/audit_a1_granule_index_to_dnb_pointer_oct17_20.py --project-root <local-project-root>`.",
    ]
    output.with_suffix(".md").write_text("\n".join(markdown) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": payload["status"],
                "fingerprint_rows": len(rows),
                "unique_a1_files_opened": len(a1_cache),
                "exact_matches": exact,
                "mismatches": len(mismatches),
                "output_json": str(output),
                "output_markdown": str(output.with_suffix(".md")),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
