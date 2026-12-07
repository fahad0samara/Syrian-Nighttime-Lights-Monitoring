from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = ROOT / "data/readiness/project_closure_2026_11"
OUT = CLOSURE / "merra2_20250407_syria_dust_event_subset_20261207"
SUMMARY = OUT / "merra2_20250407_syria_dust_event_subset_summary.json"
HOURLY = OUT / "merra2_20250407_syria_hourly_area_weighted_dust.csv"
SUBSET = OUT / "merra2_20250407_syria_bbox_hourly_3vars.csv"
README = OUT / "README.md"
NOTE = OUT / "merra2_event_crosscheck_note.md"
ARTIFACT_MANIFEST = OUT / "artifact_manifest.json"
MAIAC = (
    CLOSURE
    / "mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207"
    / "mcd19a2_sample_2025_04_07_syria_summary_v1.json"
)
AERONET = (
    CLOSURE
    / "aeronet_allpoints_maiac_overpass_collocation_2026_12_06"
    / "aeronet_allpoints_maiac_overpass_pairs_2026_12_06.csv"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    maiac = json.loads(MAIAC.read_text(encoding="utf-8"))
    with HOURLY.open(encoding="utf-8", newline="") as stream:
        hourly = list(csv.DictReader(stream))
    with AERONET.open(encoding="utf-8-sig", newline="") as stream:
        matches = [
            row
            for row in csv.DictReader(stream)
            if row["date"] == "2025-04-07"
            and row["site"] == "Tel-Aviv_University"
            and row["best_clear_land"] == "True"
            and row["matched_within_30_minutes"] == "True"
        ]
    if len(matches) != 1:
        raise ValueError(
            f"Expected one strict Tel Aviv AERONET match, found {len(matches)}"
        )
    a = matches[0]
    h = next(row for row in hourly if row["time_utc"] == "2025-04-07T06:30:00Z")
    v = summary["variables"]
    dust_labels = int(maiac["syria_dust_model_best_records"])
    if dust_labels != 13212:
        raise ValueError(f"Unexpected MAIAC dust-model count: {dust_labels}")
    if summary["bbox_grid"]["syria_cell_centres"] != 59:
        raise ValueError("Unexpected Syria grid-cell-centre count")
    if summary["time_axis"]["nearest_0645_absolute_offset_minutes"] != 15.0:
        raise ValueError("Unexpected MERRA-2 to MAIAC time offset")

    note = [
        "# 7 April 2025 dust-event cross-check: MAIAC, AERONET and MERRA-2",
        "",
        "## Matched event window",
        "",
        f"- MAIAC MCD19A2 strict best-quality dust-model labels: **{dust_labels:,}** across Syria; the labels occur in the 06:45 UTC orbit.",
        f"- MERRA-2 nearest hourly mean: **{h['time_utc']}**, 15 minutes before the MAIAC orbit, over **59** MERRA-2 grid-cell centres inside Syria.",
        f"- MERRA-2 Syria area-weighted DUEXTTAU (dust extinction AOT at 550 nm): **{float(h['DUEXTTAU_area_weighted_mean']):.4f}** at 06:30 UTC; daily mean **{v['DUEXTTAU']['syria_area_weighted_daily_mean']:.4f}**; maximum hourly mean **{v['DUEXTTAU']['syria_daily_max_hourly_mean']:.4f}**.",
        f"- MERRA-2 DUCMASS at 06:30 UTC: **{float(h['DUCMASS_area_weighted_mean']):.6g} kg m-2**; DUSMASS: **{float(h['DUSMASS_area_weighted_mean']):.6g} kg m-3**.",
        f"- AERONET Tel Aviv University: observation {a['aeronet_observation_datetime_utc']}, **{float(a['absolute_time_delta_minutes']):.2f} min** from the MAIAC orbit midpoint, **{float(a['distance_to_syria_boundary_km']):.1f} km outside Syria**.",
        f"- AERONET coarse-mode AOD500: **{float(a['aeronet_coarse_mode_aod500']):.4f}**; total Angstrom exponent **{float(a['aeronet_angstrom_alpha_total']):.4f}**. The collocated MAIAC pixel has aerosol-model code **{a['aerosol_model']} (background)**, not dust.",
        "",
        "## Interpretation",
        "",
        "The three sources are temporally close and mutually support a candidate regional coarse/dust-aerosol episode on 7 April 2025: MAIAC labels dust-model pixels inside Syria, MERRA-2 reanalysis estimates elevated dust extinction over Syria, and AERONET near the border reports a coarse-mode-dominated aerosol column. This is materially stronger event-specific context than the earlier one-day MAIAC pilot.",
        "",
        "However, MERRA-2 is a model reanalysis, not an independent observation; AERONET is outside Syria and coarse-mode AOD is not chemical speciation; the matched MAIAC pixel at the AERONET site is background model. MERRA-2's 0.5° x 0.625° grid is coarse and the subset is not a pixel-level VIIRS match. Therefore this does not establish that dust caused the cross-platform nighttime radiance bias or justify a correction factor.",
        "",
        "Decision: retain 7 April 2025 as a corroborated candidate regional dust/coarse-aerosol episode; keep systematic dust-residual validation open; apply no production correction.",
        "",
    ]
    NOTE.write_text("\n".join(note), encoding="utf-8")
    readme = [
        "# MERRA-2 7 April 2025 Syria dust-event subset",
        "",
        "- Source: NASA GES DISC M2T1NXAER.5.12.4 via Earthdata Cloud OPeNDAP DAP4",
        f"- Granule: {summary['granule']}",
        "- Three server-side variables: DUEXTTAU, DUCMASS, DUSMASS; 24 hourly means; 13 x 13 bounding grid",
        "- Syria mask: 59 grid-cell centres inside the ADM0 polygon; cosine-latitude area weighting",
        f"- Nearest hourly mean to MAIAC 06:45 UTC orbit: {h['time_utc']} (15-minute offset)",
        f"- Syria DUEXTTAU at 06:30 UTC: {float(h['DUEXTTAU_area_weighted_mean']):.4f}; daily area-weighted mean: {v['DUEXTTAU']['syria_area_weighted_daily_mean']:.4f}",
        "",
        "DAP4 returns zero-valued dimension scales for time/latitude/longitude in this subset. Time labels are therefore assigned using the MERRA-2 hourly-mean convention (00:30 through 23:30 UTC), and spatial coordinates are reconstructed from the documented global grid indices and 0.5° x 0.625° spacing. These choices are recorded in the JSON summary.",
        "",
        "MERRA-2 is model reanalysis, not direct observation or independent ground truth. This is event-specific contextual corroboration only; it is not a pixel-level VIIRS match and does not establish causality or justify correction.",
        "",
        "Only server-side subsets were transferred. No full granule was downloaded, no raw project data or production outputs were modified, and the Earthdata token was not logged or persisted in this directory.",
        "",
    ]
    README.write_text("\n".join(readme), encoding="utf-8")
    files = [SUBSET, HOURLY, SUMMARY, README, NOTE]
    manifest = {
        "file_count": len(files),
        "files": {
            path.name: {"size_bytes": path.stat().st_size, "sha256": sha256(path)}
            for path in files
        },
        "manifest_excludes_itself": True,
    }
    ARTIFACT_MANIFEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "status": "PASS_EVENT_CROSSCHECK_NOTE_AND_MANIFEST",
                "event_note": str(NOTE.relative_to(ROOT)),
                "artifact_count": len(files),
                "maiac_dust_labels": dust_labels,
                "merra2_duexttau_0630": float(h["DUEXTTAU_area_weighted_mean"]),
                "aeronet_coarse_mode_aod500": float(a["aeronet_coarse_mode_aod500"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
