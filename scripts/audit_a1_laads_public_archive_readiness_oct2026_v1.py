from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "outputs/new_study_2026/A1_LAADS_PUBLIC_ARCHIVE_FULL_HEAD_AUDIT_OCT2026_V1.json"
)
REPORT = (
    ROOT
    / "outputs/new_study_2026/A1_LAADS_PUBLIC_ARCHIVE_ACQUISITION_READINESS_OCT2026_V1.md"
)


def main() -> None:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    results = data["results"]
    groups = {}
    for row in results:
        item = groups.setdefault(
            row["family"], {"files": 0, "http_200": 0, "bytes": 0, "non_200": []}
        )
        item["files"] += 1
        if row["status"] == 200:
            item["http_200"] += 1
        if row["size_bytes"] is not None:
            item["bytes"] += row["size_bytes"]
        if row["status"] != 200:
            item["non_200"].append(row["filename"])
    total = sum(x["bytes"] for x in groups.values())
    free_bytes = 2_020_000_000
    buffer = round(total * 0.15)
    needed = total + buffer
    lines = [
        "# A1 upstream public-archive acquisition readiness — October 2026",
        "",
        "## Result",
        f"- Exact missing public-product granules checked: **{len(results)}**.",
        f"- HTTP HEAD responses: **{data['http_200']} HTTP 200**, **{data['http_404']} HTTP 404**, **{data['http_401_403']} HTTP 401/403**, **{data['other_or_error']} other/errors**.",
        f"- Known Content-Length coverage: **{data['known_size_count']}/{len(results)}**.",
        f"- Combined expected payload: **{total:,} bytes ({total / 1e9:.3f} GB decimal)**.",
        "- Method: HTTP HEAD only; no payload was downloaded.",
        "",
        "## Product-family inventory",
        "| Product | Missing granules | HEAD 200 | Expected size (GB) |",
        "|---|---:|---:|---:|",
    ]
    for fam, item in sorted(groups.items()):
        lines.append(
            f"| {fam} | {item['files']} | {item['http_200']} | {item['bytes'] / 1e9:.3f} |"
        )
    lines += [
        "",
        "## Storage gate",
        "- Last observed C: free space before this audit: approximately 2.02 GB.",
        f"- Payload alone exceeds available space by approximately **{max(0, total - free_bytes) / 1e9:.2f} GB**.",
        f"- With a 15% operational reserve, target free space is **{needed / 1e9:.2f} GB**.",
        f"- Additional capacity required above the observed free space: **{max(0, needed - free_bytes) / 1e9:.2f} GB**.",
        "- The device exposed only C: as a filesystem volume in the check; no secondary volume was available.",
        "- Therefore no bulk download was started. Do not delete existing study data to make room.",
        "",
        "## Authorization and product-identity boundaries",
        "- HEAD 200 confirms that the exact archive URL responds and exposes a size; it does not prove that a full GET is authorized or that a product's terms have been accepted.",
        "- VNP35_L2 and VJ135_L2 remain license-gated for GET based on the earlier HTTP 401 / LICENSE_REQUIRED record. Their HEAD responses do not override that restriction.",
        "- Independent CLDMSK_L2_VIIRS_* files are not substitutes for A1-referenced VNP35_L2/VJ135_L2.",
        "- The 532 unique intermediate pointer references across NPP_CMN, NPP_DNBN radiance/angles, and NPP_PTDN are not included in the 462-file public-granule payload estimate; they are not established as public downloadable products.",
        "- NASA Black Marble Collection 2.0 documentation explicitly identifies DNBN radiance/angles and PTDN as intermediate products. Their exact production artifacts and distribution route require separate provenance investigation.",
        "",
        "## Decision",
        "- Public upstream coverage is recoverable in principle for the 462 exact filenames at the tested LAADS archive URLs, subject to normal GET authorization and checksum validation.",
        "- Storage is the immediate blocker: obtain at least 24.9 GB free before staging the full 462-file set.",
        "- Acquire in small batches only after capacity is available. Verify exact filename, HTTP status, Content-Length, file signature, HDF5/NetCDF open, and SHA-256 for every completed file.",
        "- Do not substitute files from a different acquisition time, platform, collection, or processing version.",
        "",
        "Reproduction: scripts/audit_a1_laads_public_archive_readiness_oct2026_v1.py.",
        "Source HEAD evidence: outputs/new_study_2026/A1_LAADS_PUBLIC_ARCHIVE_FULL_HEAD_AUDIT_OCT2026_V1.json and matching CSV.",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(REPORT)
    print(
        f"public_files={len(results)} http200={data['http_200']} total_bytes={total} target_free_bytes={needed}"
    )


if __name__ == "__main__":
    main()
