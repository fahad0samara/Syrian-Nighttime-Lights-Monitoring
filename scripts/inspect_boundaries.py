import geopandas as gpd


def main():
    gdf1 = gpd.read_file("data/raw/boundaries/unzipped/syr_admin1.shp")
    gdf0 = gpd.read_file("data/raw/boundaries/unzipped/syr_admin0.shp")

    print("=== SYRIA ADM0 (NATIONAL) ===")
    print("Count:", len(gdf0))
    print("CRS:", gdf0.crs)
    print("Bounds:", gdf0.total_bounds)
    print("Is valid:", gdf0.is_valid.all())

    print("\\n=== SYRIA ADM1 (14 GOVERNORATES) ===")
    print("Count:", len(gdf1))
    print("CRS:", gdf1.crs)
    print("Is valid:", gdf1.is_valid.all())
    print("Total Bounds:", gdf1.total_bounds)

    # Sort by pcode
    gdf1_sorted = gdf1.sort_values("adm1_pcode")
    for _, row in gdf1_sorted.iterrows():
        pcode = row["adm1_pcode"]
        name_en = row["adm1_name"]
        name_ar = row["adm1_name1"]
        area = row["area_sqkm"]
        valid = row.geometry.is_valid
        geom_type = row.geometry.geom_type
        print(
            f"PCode: {pcode:<6} | EN: {name_en:<18} | AR: {name_ar:<16} | "
            f"Area: {area:>8.1f} km2 | Valid: {valid} ({geom_type})"
        )


if __name__ == "__main__":
    main()
