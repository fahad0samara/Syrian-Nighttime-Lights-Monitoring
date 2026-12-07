from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
from pyhdf.SD import SD, SDC
from rasterio.features import rasterize
from rasterio.transform import from_bounds

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "snow" / "mod10a1_pilot"
BOUNDARY = ROOT / "data" / "processed" / "boundaries" / "syria_adm.gpkg"
OUT = (
    ROOT
    / "data"
    / "readiness"
    / "project_closure_2026_11"
    / "mod10a1_snow_pilot_2024_02_13_code_histogram.json"
)
CRS = "+proj=sinu +R=6371007.181 +lon_0=0 +x_0=0 +y_0=0 +units=m +no_defs"
TILES = ("h20v05", "h21v05")


def hist(array, mask):
    values, counts = np.unique(array[mask], return_counts=True)
    return {str(int(value)): int(count) for value, count in zip(values, counts)}


def main() -> None:
    if OUT.exists():
        raise SystemExit("Refusing to overwrite snow code-histogram evidence.")
    gdf = (
        gpd.read_file(BOUNDARY, layer="adm1_governorates")
        .to_crs("EPSG:4326")
        .to_crs(CRS)
    )
    tile_results = []
    for tile in TILES:
        paths = list(RAW.glob(f"MOD10A1.A2024044.{tile}.061.*.hdf"))
        if len(paths) != 1:
            raise SystemExit(
                f"Expected one tile granule for {tile}; found {len(paths)}"
            )
        hdf = SD(str(paths[0]), SDC.READ)
        struct = str(hdf.attributes()["StructMetadata.0"])
        import re

        ul = re.search(r"UpperLeftPointMtrs=\(([-0-9.]+),([-0-9.]+)\)", struct)
        lr = re.search(r"LowerRightMtrs=\(([-0-9.]+),([-0-9.]+)\)", struct)
        if not ul or not lr:
            raise ValueError("Grid bounds not found")
        xmin, ymax = float(ul.group(1)), float(ul.group(2))
        xmax, ymin = float(lr.group(1)), float(lr.group(2))
        transform = from_bounds(xmin, ymin, xmax, ymax, 2400, 2400)
        mask = np.zeros((2400, 2400), dtype=bool)
        for geom in gdf.geometry:
            mask |= rasterize(
                [(geom, 1)],
                out_shape=(2400, 2400),
                transform=transform,
                fill=0,
                all_touched=False,
                dtype="uint8",
            ).astype(bool)
        snow = hdf.select("NDSI_Snow_Cover").get()
        qa = hdf.select("NDSI_Snow_Cover_Basic_QA").get()
        flags = hdf.select("NDSI_Snow_Cover_Algorithm_Flags_QA").get()
        tile_results.append(
            {
                "tile": tile,
                "footprint_pixels": int(mask.sum()),
                "ndsi_snow_cover_codes": hist(snow, mask),
                "basic_qa_codes": hist(qa, mask),
                "algorithm_flag_codes": hist(flags, mask),
                "ndsi_valid_0_100": int(
                    ((snow >= 0) & (snow <= 100) & (snow != 255))[mask].sum()
                ),
                "qa_valid_0_4": int(((qa >= 0) & (qa <= 4) & (qa != 255))[mask].sum()),
                "cloud_code_250": int((snow[mask] == 250).sum()),
                "no_decision_code_201": int((snow[mask] == 201).sum()),
                "night_code_211": int((snow[mask] == 211).sum()),
                "fill_code_255": int((snow[mask] == 255).sum()),
            }
        )
        hdf.end()
    result = {
        "date": "2024-02-13",
        "product": "MOD10A1.061",
        "tiles": tile_results,
        "interpretation": "Code-frequency diagnostic for low valid-pixel coverage; no snow class was recoded or inferred from cloud/no-decision/fill values.",
        "raw_files_modified": False,
    }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
