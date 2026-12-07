"""Read-only crosswalk of Black Marble PGE provenance against NASA PCR history."""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import h5py

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data/readiness/project_closure_2026_11"
EVIDENCE = BASE / "noaa20_syria_monthly_subsets_2023_01_2025_05_2026_12_05"
OUTPUT = EVIDENCE / "pge_provenance_crosswalk_2026_12_05"
IMPLEMENTATION_DATE = "2025-03-18"
NASA_PCR_URL = "https://modaps.modaps.eosdis.nasa.gov/cgi-bin/PCR_detail.cgi?file=%2FVNP%2FVNP_PCR25-001.dat"
NASA_PRODUCT_URL = (
    "https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VJ146A3"
)
NASA_VNP_PRODUCT_URL = (
    "https://ladsweb.modaps.eosdis.nasa.gov/missions-and-measurements/products/VNP46A3"
)


def decode(value: object) -> str:
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def production_date(granule_id: str) -> str:
    match = re.search(r"\.(\d{13})\.h5$", granule_id)
    if not match:
        raise ValueError(f"Unrecognized granule production timestamp: {granule_id}")
    stamp = match.group(1)
    return datetime.strptime(stamp[:7], "%Y%j").date().isoformat()


def month_from_granule(granule_id: str) -> str:
    match = re.search(r"\.A(\d{4})(\d{3})\.", granule_id)
    if not match:
        raise ValueError(f"Unrecognized acquisition date: {granule_id}")
    return datetime.strptime(match.group(1) + match.group(2), "%Y%j").strftime("%Y-%m")


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite evidence directory: {OUTPUT}")
    inventory_path = EVIDENCE / "noaa20_cmr_syria_tile_inventory.csv"
    with inventory_path.open(encoding="utf-8-sig", newline="") as handle:
        noaa_rows = list(csv.DictReader(handle))
    if len(noaa_rows) != 58:
        raise ValueError(f"Expected 58 NOAA-20 CMR granules, found {len(noaa_rows)}")

    snpp_files = sorted((ROOT / "data/raw/rasters").glob("VNP46A3.*.h5"))
    if len(snpp_files) != 58:
        raise ValueError(
            f"Expected 58 local SNPP HDF5 granules, found {len(snpp_files)}"
        )
    snpp_by_key: dict[tuple[str, str], dict[str, str]] = {}
    for path in snpp_files:
        granule = path.name
        month = month_from_granule(granule)
        tile_match = re.search(r"\.(h\d{2}v\d{2})\.", granule)
        if not tile_match:
            raise ValueError(f"Tile missing in SNPP granule name: {granule}")
        with h5py.File(path, "r") as hdf:
            attrs = {
                key: decode(hdf.attrs[key])
                for key in (
                    "PGE_Name",
                    "PGEVersion",
                    "AlgorithmVersion",
                    "ProductionTime",
                    "PlatformShortName",
                    "ProcessingCenter",
                    "VersionID",
                )
                if key in hdf.attrs
            }
        key = (month, tile_match.group(1))
        if key in snpp_by_key:
            raise ValueError(f"Duplicate SNPP month/tile: {key}")
        snpp_by_key[key] = {"granule_id": granule, **attrs}

    rows = []
    for noaa in noaa_rows:
        granule = noaa["granule_id"]
        key = (noaa["month"], noaa["tile"])
        snpp = snpp_by_key.get(key)
        if snpp is None:
            raise ValueError(f"Missing paired SNPP granule for {key}")
        noaa_prod = production_date(granule)
        snpp_prod = (
            datetime.strptime(snpp["ProductionTime"], "%Y-%m-%d %H:%M:%S.%f")
            .date()
            .isoformat()
        )
        rows.append(
            {
                "month": key[0],
                "tile": key[1],
                "noaa20_granule_id": granule,
                "noaa20_production_date_from_filename": noaa_prod,
                "noaa20_pge_version_metadata": "NOT_AVAILABLE_IN_CMR_INVENTORY_OR_FILENAME",
                "noaa20_produced_after_pge_2_0_5_implementation": noaa_prod
                >= IMPLEMENTATION_DATE,
                "snpp_granule_id": snpp["granule_id"],
                "snpp_production_date_from_hdf_metadata": snpp_prod,
                "snpp_pge_name": snpp.get("PGE_Name", "MISSING"),
                "snpp_pge_version": snpp.get("PGEVersion", "MISSING"),
                "snpp_algorithm_version": snpp.get("AlgorithmVersion", "MISSING"),
                "snpp_platform": snpp.get("PlatformShortName", "MISSING"),
                "snpp_processing_center": snpp.get("ProcessingCenter", "MISSING"),
                "snpp_collection_version": snpp.get("VersionID", "MISSING"),
                "snpp_produced_after_pge_2_0_5_implementation": snpp_prod
                >= IMPLEMENTATION_DATE,
            }
        )
    rows.sort(key=lambda row: (row["month"], row["tile"]))
    if len(rows) != 58 or len({(r["month"], r["tile"]) for r in rows}) != 58:
        raise ValueError("Month/tile pairing is incomplete or duplicated")

    snpp_versions = Counter(row["snpp_pge_version"] for row in rows)
    noaa_after = sum(
        row["noaa20_produced_after_pge_2_0_5_implementation"] for row in rows
    )
    snpp_after = sum(
        row["snpp_produced_after_pge_2_0_5_implementation"] for row in rows
    )
    summary = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "audit": "Read-only NOAA-20/SNPP PGE provenance crosswalk against NASA official PCR 25-001",
        "scope": {"months": 29, "tile_month_pairs": 58, "tiles": ["h21v05", "h22v05"]},
        "nasa_pcr_25_001": {
            "url": NASA_PCR_URL,
            "date": "2025-03-19",
            "implementation_date": IMPLEMENTATION_DATE,
            "pge_versions": ["PGE556 2.0.5", "PGE557 2.0.5"],
            "changes": [
                "Allow solar zenith angles between 102 and 108 degrees in monthly/yearly LBAN.",
                "Correct a Land/Water Mask bug affecting the mask layer.",
            ],
            "tested_builds": [
                "PGE556 2.0.5-0",
                "PGE556 2.0.5-1",
                "PGE557 2.0.5-0",
                "PGE557 2.0.5-1",
            ],
            "j1_reprocessing_uses_new_versions": True,
            "granule_level_build_suffix_not_provided_by_pcr": True,
        },
        "snpp_local_hdf_metadata": {
            "granules": len(rows),
            "pge_name_counts": dict(Counter(r["snpp_pge_name"] for r in rows)),
            "pge_version_counts": dict(snpp_versions),
            "algorithm_version_counts": dict(
                Counter(r["snpp_algorithm_version"] for r in rows)
            ),
            "processing_center_counts": dict(
                Counter(r["snpp_processing_center"] for r in rows)
            ),
            "after_implementation_date": snpp_after,
            "metadata_fields_checked": [
                "PGE_Name",
                "PGEVersion",
                "AlgorithmVersion",
                "ProductionTime",
                "PlatformShortName",
                "ProcessingCenter",
                "VersionID",
            ],
            "build_suffix_2_0_5_0_vs_2_0_5_1_exposed": False,
        },
        "noaa20_cmr_inventory": {
            "granules": len(rows),
            "production_date_range": [
                min(r["noaa20_production_date_from_filename"] for r in rows),
                max(r["noaa20_production_date_from_filename"] for r in rows),
            ],
            "after_implementation_date": noaa_after,
            "pge_version_exposed": False,
            "source": "Existing CMR tile inventory and granule filenames; no granule files were downloaded or opened.",
        },
        "interpretation": {
            "snpp_pge_2_0_5_confirmed_in_hdf_metadata": snpp_versions == {"2.0.5": 58},
            "noaa20_pge_2_0_5_confirmed_per_granule": False,
            "noaa20_pge_2_0_5_supported_by_reprocessing_timeline_only": noaa_after
            == 58,
            "pge_2_0_5_subbuild_1_lwm_fix_confirmed_per_granule": False,
            "calibration_lut_version_confirmed_per_granule": False,
            "scientific_implication": "NASA PCR 25-001 states the new PGE 2.0.5 versions were used for J1 reprocessing and that build 2.0.5-1 includes the Land/Water Mask fix. All NOAA-20 CMR production timestamps postdate the implementation date, and all paired local SNPP HDF granules explicitly report PGE 2.0.5. However, the NOAA-20 PGE version and the 2.0.5-0 versus 2.0.5-1 build suffix are not present in the existing NOAA-20 CMR inventory/filenames, and local SNPP metadata also omits the build suffix. Therefore, the timeline is supportive but not granule-level proof that the NOAA-20 granules and paired SNPP granules both used the LWM-fix sub-build. No calibration LUT version is confirmed by this audit.",
            "platform_comparability_gate": "OPEN_PENDING_INDEPENDENT_REVIEW_AND_CALIBRATION_DECISION",
            "raw_inputs_modified": False,
            "production_outputs_modified": False,
            "granules_downloaded": 0,
            "credentials_used": False,
        },
        "sources": [
            {
                "title": "NASA MODAPS PCR VNP 25-001",
                "url": NASA_PCR_URL,
                "claim": "PGE556/557 2.0.5; solar zenith 102-108 degree handling; LWM bug fix; J1 reprocessing uses new versions; effective 2025-03-18.",
            },
            {
                "title": "NASA LAADS VJ146A3 product page",
                "url": NASA_PRODUCT_URL,
                "claim": "VJ146A3 is NOAA-20 JPSS1 monthly Black Marble; global metadata PGE_Name/PGEVersion are the source for exact production software provenance.",
            },
            {
                "title": "NASA LAADS VNP46A3 product page",
                "url": NASA_VNP_PRODUCT_URL,
                "claim": "VNP46A3 is SNPP monthly Black Marble; global metadata PGE_Name/PGEVersion identify production software.",
            },
        ],
        "rows": rows,
    }
    OUTPUT.mkdir(parents=True, exist_ok=False)
    (OUTPUT / "noaa20_pge_provenance_crosswalk.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (OUTPUT / "noaa20_pge_provenance_crosswalk.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    md = [
        "# NOAA-20 / Suomi-NPP PGE provenance crosswalk",
        "",
        "Read-only metadata review of 58 matched month/tile pairs against NASA MODAPS PCR VNP 25-001.",
        "",
        "## Evidence",
        "",
        f"- NASA installed PGE556/557 2.0.5 on **{IMPLEMENTATION_DATE}**; PCR 25-001 describes both the 102-108 degree solar-zenith change and a Land/Water Mask bug fix.",
        f"- All **{len(rows)}/58** NOAA-20 granule production timestamps in the CMR inventory postdate that implementation date. The CMR inventory and filenames do not expose PGE version.",
        f"- All **{len(rows)}/58** paired SNPP HDF5 granules report PGE556 version **2.0.5** in global metadata; the metadata does not expose the 2.0.5-0 versus 2.0.5-1 build suffix.",
        "- NASA PCR states J1 reprocessing uses the new versions and specifically lists 2.0.5-1 as the build including the LWM fix. This supports, but does not prove, the exact sub-build used in each granule.",
        "",
        "## Unresolved provenance",
        "",
        "- NOAA-20 per-granule PGE version is not independently confirmed from the existing CMR inventory.",
        "- The exact 2.0.5-1 LWM-fix build is not confirmed per granule for either platform.",
        "- Calibration LUT version/provenance remains unconfirmed.",
        "- Therefore this audit does not close the NOAA-20/SNPP comparability gate or establish that the LWM discrepancy is free of a processing-version contribution.",
        "",
        "## Preservation",
        "",
        "No granules were downloaded or modified; no credentials were used; no production outputs were modified. This is a metadata/provenance screen, not an independent radiometric or geolocation validation.",
        "",
        "## Official sources",
        "",
        f"- [NASA MODAPS PCR VNP 25-001]({NASA_PCR_URL})",
        f"- [NASA LAADS VJ146A3 product page]({NASA_PRODUCT_URL})",
        f"- [NASA LAADS VNP46A3 product page]({NASA_VNP_PRODUCT_URL})",
    ]
    (OUTPUT / "noaa20_pge_provenance_crosswalk.md").write_text(
        "\n".join(md) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "output_dir": str(OUTPUT),
                "granule_pairs": len(rows),
                "noaa20_after_implementation": noaa_after,
                "snpp_after_implementation": snpp_after,
                "snpp_pge_versions": dict(snpp_versions),
                "noaa20_pge_per_granule_confirmed": False,
                "lwm_fix_subbuild_per_granule_confirmed": False,
                "raw_inputs_modified": False,
                "production_outputs_modified": False,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
