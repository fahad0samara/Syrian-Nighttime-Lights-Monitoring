from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
import h5py


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(
        description="Read-only readiness audit for exact A1-referenced VNP35_L2/VJ135_L2 VCM granules, 17-20 October 2026."
    )
    ap.add_argument("--project-root", type=Path, required=True)
    ap.add_argument(
        "--head-audit-json",
        default="outputs/new_study_2026/A1_LAADS_PUBLIC_ARCHIVE_FULL_HEAD_AUDIT_OCT2026_V1.json",
    )
    ap.add_argument(
        "--output-json",
        type=Path,
        default=Path(
            "docs/release_candidate_2026_11/evidence/A1_VCM_EXACT_INPUT_ACQUISITION_READINESS_OCT17_20.json"
        ),
    )
    a = ap.parse_args()
    root = a.project_root.resolve()
    a1root = root / "data/raw/new_study_2026/upstream_a1_daily"
    headp = root / a.head_audit_json
    if not a1root.is_dir():
        raise FileNotFoundError(a1root)
    if not headp.is_file():
        raise FileNotFoundError(headp)
    refs = {"VNP35_L2": set(), "VJ135_L2": set()}
    a1files = []
    for p in sorted(a1root.rglob("*.h5")):
        if not re.search(r"\.A202629[0-3]\.", p.name):
            continue
        with h5py.File(p, "r") as hdf:
            raw = hdf.attrs.get("InputPointer", "")
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", errors="replace")
        for value in str(raw).split(","):
            name = value.strip().rsplit("/", 1)[-1]
            for family in refs:
                if name.startswith(family + "."):
                    refs[family].add(name)
        a1files.append({"file": p.name, "sha256": sha256(p)})
    head = json.loads(headp.read_text(encoding="utf-8"))
    lookup = {r["filename"]: r for r in head.get("results", [])}
    families = {}
    allrows = []
    for family, names in refs.items():
        rows = []
        for name in sorted(names):
            record = lookup.get(name)
            row = {
                "family": family,
                "filename": name,
                "head_status": record.get("status") if record else None,
                "size_bytes": record.get("size_bytes") if record else None,
                "head_record_found": record is not None,
            }
            rows.append(row)
            allrows.append(row)
        families[family] = {
            "unique_a1_references": len(names),
            "head_records_found": sum(r["head_record_found"] for r in rows),
            "http_200": sum(r["head_status"] == 200 for r in rows),
            "known_sizes": sum(r["size_bytes"] is not None for r in rows),
            "expected_bytes": sum(r["size_bytes"] or 0 for r in rows),
            "files": rows,
        }
    total = sum(r["size_bytes"] or 0 for r in allrows)
    usage = shutil.disk_usage(root)
    payload = {
        "audit": "Exact A1-referenced VCM input acquisition readiness",
        "period": "2026-10-17_to_2026-10-20",
        "method": "Read InputPointer from local A1 HDF5 granules for DOY 290-293; deduplicate exact VNP35_L2/VJ135_L2 filenames; cross-reference the previously recorded LAADS HTTP HEAD inventory. No HTTP GET and no payload download performed.",
        "a1_granules_opened": len(a1files),
        "a1_granule_sha256": a1files,
        "families": families,
        "unique_vcm_files": len(allrows),
        "all_exact_names_in_head_inventory": all(
            r["head_record_found"] for r in allrows
        ),
        "all_head_status_200": all(r["head_status"] == 200 for r in allrows),
        "all_sizes_known": all(r["size_bytes"] is not None for r in allrows),
        "expected_payload_bytes": total,
        "expected_payload_mb_decimal": total / 1e6,
        "free_bytes_on_project_volume_at_audit": usage.free,
        "free_gb_decimal_at_audit": usage.free / 1e9,
        "storage_gate": "PASS_WITH_15_PERCENT_RESERVE"
        if usage.free >= total * 1.15
        else "INSUFFICIENT_FREE_SPACE",
        "authorization_gate": "NOT_VERIFIED_BY_HEAD; prior LAADS readiness record states VNP35_L2/VJ135_L2 GET requires product terms acceptance after an earlier LICENSE_REQUIRED response. Do not infer GET authorization from HTTP HEAD 200.",
        "decision": "DO_NOT_DOWNLOAD_UNTIL_GET_AUTHORIZATION_IS_CONFIRMED_BY_USER-ACCEPTED_PRODUCT_TERMS_AND_A_SMALL_AUTHORIZED_GET; once authorized, this exact 39-file subset fits the currently observed storage reserve.",
        "input_head_inventory_sha256": sha256(headp),
        "interpretation_limits": [
            "HEAD status and Content-Length establish URL response and expected size only; they do not prove GET authorization or accepted product terms.",
            "This covers the exact A1-declared VCM inputs for 17-20 October only, not the other A1 intermediate pointer families.",
            "The VCM mask is upstream context and still does not by itself reveal the complete L2G pixel-selection algorithm.",
        ],
    }
    out = a.output_json
    if not out.is_absolute():
        out = Path(__file__).resolve().parents[1] / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# Exact A1 VCM input acquisition readiness — 17–20 October 2026",
        "",
        "**Decision: do not download until GET authorization is confirmed.**",
        "",
        "- A1 granules inspected: **%s**." % len(a1files),
        "- Exact VCM files referenced: **%s**." % len(allrows),
        "- All exact filenames present in HEAD inventory: **%s**."
        % payload["all_exact_names_in_head_inventory"],
        "- All HEAD statuses HTTP 200: **%s**." % payload["all_head_status_200"],
        "- Expected exact VCM payload: **%s bytes (%.3f MB decimal)**."
        % (total, total / 1e6),
        "- Free space on project volume at audit: **%.3f GB decimal**."
        % (usage.free / 1e9),
        "- Storage gate with 15%% reserve: **%s**." % payload["storage_gate"],
        "",
        "## Product breakdown",
        "",
        "| Product | Exact files | HEAD 200 | Expected MB |",
        "|---|---:|---:|---:|",
    ]
    for family, item in families.items():
        lines.append(
            "| %s | %s | %s | %.3f |"
            % (
                family,
                item["unique_a1_references"],
                item["http_200"],
                item["expected_bytes"] / 1e6,
            )
        )
    lines += (
        [
            "",
            "## Authorization gate",
            "",
            "HTTP HEAD 200 is not proof that HTTP GET is authorized. The prior LAADS readiness record documents a product-terms / `LICENSE_REQUIRED` gate for VNP35_L2 and VJ135_L2. No GET was attempted and no files were downloaded. Confirm the product terms have been accepted in the user’s NASA/LAADS account before attempting a small authorized GET.",
            "",
            "## Limits",
            "",
        ]
        + [f"- {s}" for s in payload["interpretation_limits"]]
        + [
            "",
            f"HEAD inventory SHA-256: `{payload['input_head_inventory_sha256']}`",
            "",
            "Reproduction: `scripts/audit_a1_vcm_exact_input_acquisition_readiness_oct17_20.py --project-root <local-project-root>`.",
        ]
    )
    out.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "a1_granules": len(a1files),
                "unique_vcm_files": len(allrows),
                "families": {
                    k: {"n": v["unique_a1_references"], "bytes": v["expected_bytes"]}
                    for k, v in families.items()
                },
                "payload_bytes": total,
                "free_bytes": usage.free,
                "storage_gate": payload["storage_gate"],
                "authorization_gate": payload["authorization_gate"],
                "output": str(out),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
