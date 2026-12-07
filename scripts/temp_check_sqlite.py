from pathlib import Path
import sqlite3

ROOT = Path(r".")
DB = ROOT / "data/processed/boundaries/syria_adm.gpkg"


def main() -> None:
    if not DB.is_file():
        raise FileNotFoundError(DB)
    uri = DB.resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(uri, uri=True) as con:
        cur = con.cursor()
        for row in cur.execute(
            "SELECT table_name, data_type, identifier, description, last_change, min_x, min_y, max_x, max_y, srs_id FROM gpkg_contents"
        ).fetchall():
            print("gpkg_contents:", row)
        for row in cur.execute(
            "SELECT srs_name, srs_id, organization, organization_coordsys_id FROM gpkg_spatial_ref_sys"
        ).fetchall():
            print("gpkg_spatial_ref_sys:", row)
        for row in cur.execute(
            "SELECT table_name, column_name, geometry_type_name, srs_id, z, m FROM gpkg_geometry_columns"
        ).fetchall():
            print("gpkg_geometry_columns:", row)


if __name__ == "__main__":
    main()
