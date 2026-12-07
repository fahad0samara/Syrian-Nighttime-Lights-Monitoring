from __future__ import annotations

import json
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
from pyhdf.SD import SD, SDC
from rasterio.features import rasterize
from rasterio.transform import from_bounds

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "aerosol" / "mcd19a2_pilot"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "mcd19a2_aod_range_discrepancy_diagnostic.json"
)
TILES = ("h20v05", "h21v05")
GUIDE_TABLE_RANGE = (-100, 8000)
GRANULE_ATTRIBUTE_RANGE = (-100, 6000)
FILL = -28672


def decode(value) -> str:
    return (
        value.decode("utf-8", errors="replace")
        if isinstance(value, bytes)
        else str(value)
    )


def parse_bounds(metadata: str):
    ul = re.search(r"UpperLeftPointMtrs=\(([-0-9.]+),([-0-9.]+)\)", metadata)
    lr = re.search(r"LowerRightMtrs=\(([-0-9.]+),([-0-9.]+)\)", metadata)
    if not ul or not lr:
        raise ValueError("Cannot parse sinusoidal bounds")
    return (
        float(ul.group(1)),
        float(lr.group(2)),
        float(lr.group(1)),
        float(ul.group(2)),
    )


def main():
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite existing evidence: {OUT}")
    gdf = gpd.read_file(BOUNDARY, layer="adm1_governorates").to_crs(
        "+proj=sinu +R=6371007.181 +lon_0=0 +x_0=0 +y_0=0 +units=m +no_defs"
    )
    granules = []
    totals = {
        "all_tile_valid_nonfill": 0,
        "all_tile_6001_8000": 0,
        "all_tile_gt_8000": 0,
        "syria_valid_nonfill": 0,
        "syria_6001_8000": 0,
        "syria_gt_8000": 0,
        "syria_strict_guide_valid": 0,
        "syria_strict_file_valid": 0,
        "syria_strict_6001_8000": 0,
        "syria_strict_gt_8000": 0,
    }
    for tile in TILES:
        matches = list(RAW.glob(f"MCD19A2.A2024226.{tile}.061.*.hdf"))
        if len(matches) != 1:
            raise RuntimeError(
                f"Expected exactly one pilot granule for {tile}; found {len(matches)}"
            )
        path = matches[0]
        hdf = SD(str(path), SDC.READ)
        attrs = hdf.attributes()
        bounds = parse_bounds(decode(attrs["StructMetadata.0"]))
        shape = (1200, 1200)
        transform = from_bounds(*bounds, shape[1], shape[0])
        syria_mask = rasterize(
            [(geom, 1) for geom in gdf.geometry],
            out_shape=shape,
            transform=transform,
            fill=0,
            all_touched=False,
            dtype="uint8",
        ).astype(bool)
        aod_sds = hdf.select("Optical_Depth_047")
        aod = aod_sds.get()
        aod_attrs = aod_sds.attributes()
        file_range = [int(v) for v in aod_attrs["valid_range"]]
        qa = hdf.select("AOD_QA").get().astype(np.uint16, copy=False)
        nonfill = aod != FILL
        valid = nonfill & (aod >= GUIDE_TABLE_RANGE[0]) & (aod <= GUIDE_TABLE_RANGE[1])
        guide_only = (
            nonfill & (aod > GRANULE_ATTRIBUTE_RANGE[1]) & (aod <= GUIDE_TABLE_RANGE[1])
        )
        above_guide = nonfill & (aod > GUIDE_TABLE_RANGE[1])
        cloud = qa & 0b111
        surface = (qa >> 3) & 0b11
        adjacency = (qa >> 5) & 0b111
        aod_quality = (qa >> 8) & 0b1111
        glint = (qa >> 12) & 1
        strict = (
            (qa != 0)
            & (aod_quality == 0)
            & (cloud == 1)
            & (surface == 0)
            & (adjacency == 0)
            & (glint == 0)
        )
        # The range-specific valid population is kept separate from QA eligibility.
        strict_guide = strict & valid
        strict_file = (
            strict & (aod != FILL) & (aod >= file_range[0]) & (aod <= file_range[1])
        )
        record = {
            "file": path.name,
            "tile": tile,
            "sds": "Optical_Depth_047",
            "dtype": str(aod.dtype),
            "shape": list(aod.shape),
            "sds_fill": int(aod_attrs.get("_FillValue", FILL)),
            "sds_valid_range": file_range,
            "sds_scale_factor": float(aod_attrs.get("scale_factor", 0.001)),
            "guide_table_range": list(GUIDE_TABLE_RANGE),
            "nonfill_valid_under_guide_count": int(valid.sum()),
            "raw_count_6001_to_8000_all_orbits": int(guide_only.sum()),
            "raw_count_above_8000_all_orbits": int(above_guide.sum()),
            "raw_max_nonfill": int(aod[aod != FILL].max()),
            "syria_valid_under_guide_count": int(valid[:, syria_mask].sum()),
            "syria_count_6001_to_8000_all_orbits": int(guide_only[:, syria_mask].sum()),
            "syria_count_above_8000_all_orbits": int(above_guide[:, syria_mask].sum()),
            "syria_strict_guide_valid_count": int(strict_guide[:, syria_mask].sum()),
            "syria_strict_file_valid_count": int(strict_file[:, syria_mask].sum()),
            "syria_strict_count_6001_to_8000": int(
                (strict_guide & guide_only)[:, syria_mask].sum()
            ),
            "syria_strict_count_above_8000": int(
                (strict_guide & above_guide)[:, syria_mask].sum()
            ),
            "science_quality_flag": re.search(
                r"OBJECT\s*=\s*SCIENCEQUALITYFLAG.*?VALUE\s*=\s*([^\r\n]+)",
                decode(attrs.get("CoreMetadata.0", "")),
                flags=re.DOTALL,
            )
            .group(1)
            .strip()
            .strip('"')
            if re.search(
                r"OBJECT\s*=\s*SCIENCEQUALITYFLAG.*?VALUE\s*=\s*([^\r\n]+)",
                decode(attrs.get("CoreMetadata.0", "")),
                flags=re.DOTALL,
            )
            else None,
        }
        for key in totals:
            if key == "all_tile_valid_nonfill":
                totals[key] += record["nonfill_valid_under_guide_count"]
            elif key == "all_tile_6001_8000":
                totals[key] += record["raw_count_6001_to_8000_all_orbits"]
            elif key == "all_tile_gt_8000":
                totals[key] += record["raw_count_above_8000_all_orbits"]
            elif key == "syria_valid_nonfill":
                totals[key] += record["syria_valid_under_guide_count"]
            elif key == "syria_6001_8000":
                totals[key] += record["syria_count_6001_to_8000_all_orbits"]
            elif key == "syria_gt_8000":
                totals[key] += record["syria_count_above_8000_all_orbits"]
            elif key == "syria_strict_guide_valid":
                totals[key] += record["syria_strict_guide_valid_count"]
            elif key == "syria_strict_file_valid":
                totals[key] += record["syria_strict_file_valid_count"]
            elif key == "syria_strict_6001_8000":
                totals[key] += record["syria_strict_count_6001_to_8000"]
            elif key == "syria_strict_gt_8000":
                totals[key] += record["syria_strict_count_above_8000"]
        granules.append(record)
        hdf.end()

    result = {
        "audit": "Read-only MCD19A2 C6.1 AOD valid-range discrepancy diagnostic",
        "date": "2024-08-13",
        "tiles": list(TILES),
        "comparison": {
            "C6.1_user_guide_table_5_3": list(GUIDE_TABLE_RANGE),
            "C6.1_user_guide_section_2_narrative_max_aod_047": 6.0,
            "pilot_granule_sds_valid_range_attribute": list(GRANULE_ATTRIBUTE_RANGE),
            "interpretation": "The guide is internally inconsistent: Table 5.3 permits raw 8000 (AOD 8.0), while Section 2 says C6.1 increased maximum AOD at 0.47 um to 6.0; pilot granules also declare raw maximum 6000. Keep this as an unresolved documentation/product-metadata discrepancy rather than selecting one silently.",
        },
        "totals": totals,
        "granules": granules,
        "limitations": [
            "Only the two existing 2024-08-13 pilot granules were examined.",
            "This does not validate AOD retrieval accuracy or dust classification.",
            "No source data, raw granules, or production indicators were modified.",
        ],
        "raw_aerosol_modified": False,
        "raw_vnp46a3_modified": False,
        "historical_production_outputs_modified": False,
        "output": str(OUT.relative_to(ROOT)),
    }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(OUT), "totals": totals}, indent=2))


if __name__ == "__main__":
    main()
