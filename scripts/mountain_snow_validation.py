"""
Mountain Snow Validation Test Script
Project: Syrian Nighttime Lights Monitoring
Scope: 4 Representative Mountain Zones in Syria
"""

import geopandas as gpd
from shapely.geometry import box
import os

ZONES_GEOJSON = "data/processed/boundaries/mountain_test_zones.geojson"


def define_mountain_zones():
    """
    Defines 4 high-elevation test zones across Syria's mountain chains:
    1. Mount Hermon (Jabal al-Shaykh, Quneitra / Rif Dimashq border, up to 2,814m)
    2. Anti-Lebanon Mountain Crest (Rif Dimashq, elevations > 2,000m)
    3. Syrian Coastal Mountain Range (Jabal al-Ansariyya, Lattakia / Tartous, elevations > 1,500m)
    4. Jabal al-Druze (As-Sweida, volcanic peak, elevation ~1,800m)
    """
    zones = [
        {
            "zone_id": "MNT_HERMON",
            "name_en": "Mount Hermon (Jabal al-Shaykh)",
            "name_ar": "جبل الشيخ",
            "governorates": ["Quneitra (SY14)", "Rural Damascus (SY03)"],
            "elevation_m": "2,000 - 2,814",
            "geometry": box(35.75, 33.25, 36.00, 33.50),
        },
        {
            "zone_id": "MNT_ANTI_LEBANON",
            "name_en": "Anti-Lebanon Crest",
            "name_ar": "سلسلة جبال لبنان الشرقية",
            "governorates": ["Rural Damascus (SY03)"],
            "elevation_m": "1,800 - 2,400",
            "geometry": box(36.05, 33.60, 36.35, 34.10),
        },
        {
            "zone_id": "MNT_COASTAL_RANGE",
            "name_en": "Syrian Coastal Range (Jabal al-Ansariyya)",
            "name_ar": "جبال الساحل السوري",
            "governorates": ["Lattakia (SY06)", "Tartous (SY10)", "Hama (SY05)"],
            "elevation_m": "1,200 - 1,560",
            "geometry": box(35.95, 35.10, 36.30, 35.65),
        },
        {
            "zone_id": "MNT_JABAL_DRUZE",
            "name_en": "Jabal al-Druze (Jabal al-Arab)",
            "name_ar": "جبل الدروز (جبل العرب)",
            "governorates": ["As-Sweida (SY13)"],
            "elevation_m": "1,400 - 1,803",
            "geometry": box(36.60, 32.55, 36.90, 32.85),
        },
    ]

    gdf = gpd.GeoDataFrame(zones, crs="EPSG:4326")
    os.makedirs(os.path.dirname(ZONES_GEOJSON), exist_ok=True)
    gdf.to_file(ZONES_GEOJSON, driver="GeoJSON")
    print(f"Saved 4 mountain validation zones to {ZONES_GEOJSON}")
    for z in zones:
        print(
            f"  {z['zone_id']}: {z['name_en']} ({z['elevation_m']}m) in {z['governorates']}"
        )
    return gdf


if __name__ == "__main__":
    define_mountain_zones()
