from __future__ import annotations

import csv
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = (
    ROOT
    / "data/readiness/project_closure_2026_11/issue871_cmr_archive_revisions_2026_12_07"
)
OUT.mkdir(parents=True, exist_ok=True)
CMR = "https://cmr.earthdata.nasa.gov/search"
COLLECTIONS = {
    "VNP46A1": "C2980666614-LAADS",
    "VNP46A2": "C3365931269-LAADS",
    "VNP46A3": "C3860061042-LAADS",
    "VJ146A1": "C3370752133-LAADS",
    "VJ146A2": "C3370789118-LAADS",
    "VJ146A3": "C3860058910-LAADS",
}
TILES = {"h21v05", "h22v05"}
SPECS = {
    "VNP46A1": {
        "start": "2024-08-13T00:00:00Z",
        "end": "2024-09-29T00:00:00Z",
        "doys": set(range(226, 273)),
        "expected": 94,
    },
    "VNP46A2": {
        "start": "2024-08-13T00:00:00Z",
        "end": "2024-10-06T00:00:00Z",
        "doys": set(range(226, 280)),
        "expected": 108,
    },
    "VNP46A3": {
        "start": "2024-08-01T00:00:00Z",
        "end": "2024-10-01T00:00:00Z",
        "doys": {214, 245},
        "expected": 4,
    },
}
HEADERS = {"User-Agent": "SyrianNighttimeLightsMonitoring-closure-audit/1.0"}


def get_json(url: str, *, params=None, headers=None):
    response = requests.get(url, params=params, headers=headers or HEADERS, timeout=60)
    response.raise_for_status()
    return response.json()


def acquisition_key(name: str):
    match = re.search(r"\.A2024(\d{3})\.(h\d{2}v\d{2})\.", name)
    if not match:
        return None
    return int(match.group(1)), match.group(2)


def inspect_granule(product: str, collection_id: str, entry: dict):
    concept_id = entry["id"]
    metadata = get_json(
        f"{CMR}/concepts/{concept_id}",
        headers={"Accept": "application/vnd.nasa.cmr.umm+json", **HEADERS},
    )
    revision = requests.get(
        f"{CMR}/concepts/{concept_id}/2.native", headers=HEADERS, timeout=60
    )
    granule = metadata.get("DataGranule") or {}
    provider_dates = metadata.get("ProviderDates") or []
    inserts = [
        x.get("Date") for x in provider_dates if x.get("Type", "").lower() == "insert"
    ]
    updates = [
        x.get("Date") for x in provider_dates if x.get("Type", "").lower() == "update"
    ]
    key = acquisition_key(entry.get("producer_granule_id", ""))
    return {
        "product": product,
        "collection_concept_id": collection_id,
        "concept_id": concept_id,
        "producer_granule_id": entry.get("producer_granule_id"),
        "acquisition_doy": key[0] if key else None,
        "tile": key[1] if key else None,
        "production_datetime": granule.get("ProductionDateTime"),
        "pge_version": (metadata.get("PGEVersionClass") or {}).get("PGEVersion"),
        "insert_date": ";".join(inserts),
        "update_date": ";".join(updates),
        "revision_2_http_status": revision.status_code,
        "data_url": next(
            (
                x.get("href")
                for x in entry.get("links", [])
                if x.get("rel", "").endswith("data#")
                and x.get("type") == "application/x-hdf5"
            ),
            "",
        ),
    }


def main():
    rows = []
    collection_rows = []
    summary = {
        "scope": {
            "A1": "2024 DOY 226-272 inclusive; two Syria-adjacent tiles",
            "A2": "2024 DOY 226-279 inclusive; two Syria-adjacent tiles",
            "A3": "monthly starts DOY 214 and 245 (August and September 2024); two tiles",
            "tiles": sorted(TILES),
        },
        "products": {},
    }

    for product, collection_id in COLLECTIONS.items():
        coll = get_json(
            f"{CMR}/collections.json",
            params={"provider": "LAADS", "short_name": product, "page_size": 100},
        )
        for item in coll.get("feed", {}).get("entry", []):
            collection_rows.append(
                {
                    "product": product,
                    "concept_id": item.get("id"),
                    "version": item.get("version_id"),
                    "start_date": item.get("time_start"),
                    "end_date": item.get("time_end"),
                }
            )

    for product, spec in SPECS.items():
        collection_id = COLLECTIONS[product]
        payload = get_json(
            f"{CMR}/granules.json",
            params={
                "collection_concept_id": collection_id,
                "temporal": f"{spec['start']},{spec['end']}",
                "bounding_box": "35,32,43,38",
                "page_size": 2000,
            },
        )
        entries = payload.get("feed", {}).get("entry", [])
        selected = []
        for entry in entries:
            key = acquisition_key(entry.get("producer_granule_id", ""))
            if key and key[0] in spec["doys"] and key[1] in TILES:
                selected.append(entry)

        product_summary = {
            "collection_concept_id": collection_id,
            "cmr_bbox_temporal_hits": int(
                payload.get("feed", {}).get("hits", len(entries))
            ),
            "selected_granules": len(selected),
            "expected_granules": spec["expected"],
            "missing_date_tile_pairs": [],
            "production_dates": [],
            "pge_versions": {},
            "provider_update_dates": [],
            "revision_2_http_status": {},
        }
        got = {acquisition_key(x["producer_granule_id"]) for x in selected}
        expected = {(d, tile) for d in spec["doys"] for tile in TILES}
        product_summary["missing_date_tile_pairs"] = [
            {"doy": d, "tile": tile} for d, tile in sorted(expected - got)
        ]

        results = []
        with ThreadPoolExecutor(max_workers=12) as pool:
            futures = [
                pool.submit(inspect_granule, product, collection_id, entry)
                for entry in selected
            ]
            for future in as_completed(futures):
                results.append(future.result())
        rows.extend(results)
        for row in results:
            if row["production_datetime"]:
                product_summary["production_dates"].append(row["production_datetime"])
            if row["update_date"]:
                product_summary["provider_update_dates"].extend(
                    row["update_date"].split(";")
                )
            pge = str(row["pge_version"])
            product_summary["pge_versions"][pge] = (
                product_summary["pge_versions"].get(pge, 0) + 1
            )
            status = str(row["revision_2_http_status"])
            product_summary["revision_2_http_status"][status] = (
                product_summary["revision_2_http_status"].get(status, 0) + 1
            )
        product_summary["production_dates"].sort()
        product_summary["provider_update_dates"].sort()
        summary["products"][product] = product_summary

    source_csv = (
        ROOT
        / "data/readiness/project_closure_2026_11/vnp46_lut_cmr_provenance_reconciliation_2026_12_05/vnp46_lut_cmr_provenance_daily_records_2026_12_05.csv"
    )
    source_ids = set()
    with source_csv.open(encoding="utf-8-sig", newline="") as handle:
        for item in csv.DictReader(handle):
            if item.get("product") == "VNP46A1":
                source_ids.add(item.get("producer_granule_id"))
    current_a1_ids = {
        x["producer_granule_id"] for x in rows if x["product"] == "VNP46A1"
    }
    summary["a1_identity_reconciliation"] = {
        "source_csv_ids": len(source_ids),
        "current_cmr_ids": len(current_a1_ids),
        "same_identity_set": source_ids == current_a1_ids,
        "only_in_source_csv": sorted(source_ids - current_a1_ids),
        "only_in_current_cmr": sorted(current_a1_ids - source_ids),
    }
    summary["collection_inventory"] = collection_rows

    csv_path = OUT / "current_a1_a2_a3_cmr_granule_inventory.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(
            sorted(rows, key=lambda x: (x["product"], x["acquisition_doy"], x["tile"]))
        )
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (OUT / "README.md").write_text(
        "# Issue 871 CMR archive and revision inventory — 7 December 2026\n\n"
        "Metadata-only query of LAADS CMR Collection 2.0. Scope: VNP46A1 DOY 226–272, "
        "VNP46A2 DOY 226–279, and August/September VNP46A3 monthly granules, for tiles h21v05/h22v05. "
        "The collection inventory also checks NOAA-20 VJ146A1/A2/A3 collection records. "
        "For each selected granule, current UMM-G metadata was retrieved and CMR revision 2 was tested. "
        "No science files were downloaded.\n\n"
        "A missing CMR granule is an archive coverage finding for this query scope; it is not automatically "
        "a sensor outage or proof of non-production. Provider Update dates must not be interpreted as proof "
        "that a science payload was regenerated. The CMR revision-2 test is a metadata-history check, not a "
        "byte-level archive replacement test. A2/A3 OPeNDAP DAS access was not available because LAADS "
        "redirected to Earthdata Login; their upstream LUT/InputPointer lineage is therefore not established here.\n",
        encoding="utf-8",
    )
    script_path = Path(__file__)
    artifacts = []
    for path in sorted(OUT.iterdir()):
        if path.is_file() and path.name != "artifact_hashes.json":
            artifacts.append(
                {
                    "path": path.name,
                    "size_bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    (OUT / "artifact_hashes.json").write_text(
        json.dumps(
            {
                "artifacts": artifacts,
                "source_script": str(script_path.relative_to(ROOT)),
                "source_script_sha256": hashlib.sha256(
                    script_path.read_bytes()
                ).hexdigest(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    print("ARTIFACTS", json.dumps(artifacts, indent=2))


if __name__ == "__main__":
    main()
