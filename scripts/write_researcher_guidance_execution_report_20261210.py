import json,csv
from pathlib import Path
import pandas as pd,numpy as np
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
OUT=R/"outputs/new_study_2026/researcher_guidance_execution_20261210"
if OUT.exists():raise FileExistsError(OUT)
A=R/"outputs/new_study_2026/aerosol_8date_deepblue_darktarget_analysis_20261210"
M=R/"outputs/new_study_2026/merra2_monthly_dust_29months_20261210"
D=R/"outputs/new_study_2026/merra2_duangstr_seasonality_control_20261210"
U=R/"outputs/new_study_2026/utc_swath_inference_20261210_v3"
X=R/"outputs/new_study_2026/utc_swath_mismatch_radiance_stratification_20261210_v4"
a=json.loads((A/"aerosol_8date_analysis_addendum.json").read_text(encoding="utf-8"))
asum=json.loads((A/"aerosol_8date_analysis_summary.json").read_text(encoding="utf-8"))
m=json.loads((M/"merra2_monthly_dust_29months_summary.json").read_text(encoding="utf-8"))
d=json.loads((D/"seasonality_adjusted_robustness.json").read_text(encoding="utf-8"))
u=json.loads((U/"utc_swath_inference_corrected_summary_20261210.json").read_text(encoding="utf-8"))
x=json.loads((X/"utc_swath_mismatch_residual_stratification_summary.json").read_text(encoding="utf-8"))
strata=pd.read_csv(X/"utc_swath_mismatch_platform_residual_strata_4date_2tile.csv")
# Extract the three actual mismatch clusters and compare robust medians with the corresponding both-agree baseline.
clusters=[]
for row in strata[strata.group.isin(["snpp_only_mismatch","noaa20_only_mismatch","both_mismatch"]) & (strata.quality_subset=="all_valid_radiance")].to_dict("records"):
 if row["n"]<=0:continue
 base=strata[(strata.date==row["date"])&(strata.tile==row["tile"])&(strata.group=="both_agree")&(strata.quality_subset=="all_valid_radiance")]
 if len(base):
  b=base.iloc[0].to_dict()
  clusters.append({"date":row["date"],"tile":row["tile"],"mismatch_group":row["group"],"mismatch_n":int(row["n"]),
   "mismatch_median_residual":float(row["median"]),"agree_n":int(b["n"]),"agree_median_residual":float(b["median"]),
   "median_delta_vs_agree":float(row["median"]-b["median"]),"mismatch_mae":float(row["mae"]),"agree_mae":float(b["mae"])})
# The single most relevant event-level correlations.
ev=asum["descriptive_spearman_correlations_n8"]
dust_event={k:v for k,v in ev.items() if "DUEXTTAU" in k or "dust_best_share" in k}
# Monthly metrics for core variables.
monthly={}
for rv,z in m["correlations"].items():
 monthly[rv]={}
 for key in ["DUEXTTAU_area_weighted_mean","DUANGSTR_area_weighted_mean","DUEXTT25_area_weighted_mean","dust_pm25_aot_share_pct"]:
  q=z.get(key,{})
  if q:monthly[rv][key]={"levels":q["monthly_levels"],"first_differences":q["first_differences"]}
season={}
for rv,z in d["by_residual"].items():
 season[rv]={}
 for key in ["DUANGSTR","PM25_dust_share","DUEXTTAU"]:
  q=z[key]
  season[rv][key]={"levels":q["levels"],"first_differences":q["first_differences"],
   "month_of_year_anomalies":q["month_of_year_anomalies"],
   "partial_spearman_season_dust_snow":q["partial_spearman_season_dust_snow"]}
  if "partial_spearman_plus_PM25_share" in q:season[rv][key]["partial_spearman_plus_PM25_share"]=q["partial_spearman_plus_PM25_share"]
summary={
 "status":"RESEARCHER_GUIDANCE_EXECUTED_DUST_SCREENING_CLOSED_WITH_LIMITATIONS",
 "researcher_guidance":{
  "Robert_C_Levy":{"recommendations":["Use VIIRS Deep Blue in arid regions and compare Dark Target where retrieval coverage permits.","Use aerosol optical depth and Angstrom/particle-size information.","Track previous/event/next-day aerosol and reanalysis/forecast context."],
   "execution":["Eight targeted event/control dates analyzed with AERDB and AERDT.","AERONET point checks completed.","MERRA-2 72-hour previous/event/next-day context retrieved for the eight dates.","MERRA-2 monthly dust loading and size indicators retrieved for all 29 residual-screen months."]},
  "Zhuosen_Wang":{"recommendations":["Intermediate processing files are temporary/unavailable.","No explicit native per-pixel swath lineage layer is supplied.","Use UTC_Time and the six-minute VNP02DNB/VJ102DNB granule start times to infer the source swath."],
   "execution":["UTC_Time-to-L1B six-minute swath inference completed for 16 A1 granules across four dates and two tiles.","All cells with valid UTC_Time/Granule metadata matched exactly one L1B swath interval; zero unmatched per-file cells.","L2G Granule-index disagreement quantified and stratified against same-date cross-platform A1 radiance residuals."]}},
 "aerosol_8date":{
  "verified_files":32,"aeronet":a["aeronet"],"aeronet_same_site_date_cross_platform_pairs":a["aeronet_same_site_date_cross_platform_pairs"],
  "deepblue_cross_platform":a["deepblue_near_simultaneous_cross_platform_6km"],
  "darktarget_cross_platform":a["darktarget_near_simultaneous_cross_platform_6km"],
  "deepblue_darktarget_same_platform":a["deepblue_vs_darktarget_same_platform_6km"],
  "processing_versions":a["upstream_processing_versions_by_product_platform"],
  "event_dust_correlations_n8":dust_event,
  "cross_platform_aod_offset_vs_dust":a["cross_platform_aod_offset_vs_dust_indicators"]},
 "merra2_monthly_29months":{"collection":m["collection"],"collection_concept_id":m["collection_concept_id"],
  "months":m["months"],"granules":m["granules"],"syria_grid_cell_centres":m["syria_grid_cell_centres"],
  "variables":m["variables"],"correlations":monthly,"seasonality_robustness":season},
 "utc_swath_lineage":{
  "period":"2026-10-17_to_2026-10-20","A1_granules":16,"valid_utc_cells_by_platform":x["valid_utc_counts_by_platform"],
  "mismatch_cells_by_platform":x["mismatch_counts_by_platform"],"mismatch_rate_pct_by_platform":x["mismatch_rate_pct_by_platform"],
  "combined_mismatch_rate_pct":x["combined_mismatch_rate_pct"],"per_file":x["per_file"],
  "mismatch_groups":u["granule_index_comparison"],"radiance_residual_strata":clusters},
 "external_access":{"LAADS_support_ticket":"116452","status":"AUTOMATED_ACKNOWLEDGEMENT_ONLY; technical resolution not received; VNP35_L2/VJ135_L2 additional downloads remain blocked."},
 "decisions":{
  "dust_loading":"No evidence of a national 29-month association between MERRA-2 DUEXTTAU and NOAA20-SNPP monthly radiance residual.",
  "dust_size":"DUANGSTR and PM2.5 dust share show raw seasonal-level association, but the relationship weakens after seasonal controls and is absent in month-to-month first differences; treat as hypothesis only.",
  "event_scale":"The selected eight dates show event-level Deep Blue dust-type variation that co-varies with MERRA-2 DUEXTTAU, but the sample is targeted and not causal.",
  "cross_platform_aod":"The Syria-wide Deep Blue AOD offset is positive on 7/8 selected dates, but station-level AERONET paired comparisons are mixed and upstream L1/LUT versions differ by platform.",
  "swath_mismatch":"1.564% of valid platform-cell records disagree between UTC-inferred six-minute L1B swath and L2G Granule index; all disagreements are concentrated in three file/tile cases. The residual direction is not consistent across mismatch clusters.",
  "correction_factor":"NOT_JUSTIFIED",
  "production_data_modified":False},
 "limitations":["AERONET stations are outside Syria; AOD500 versus AOD550 was not spectrally adjusted.",
  "The eight aerosol dates are a targeted event/control sample, not a full 29-month AERDB/AERDT series.",
  "MERRA-2 monthly product is coarse-grid reanalysis, not ground truth; 59 Syria grid-cell centres.",
  "DUANGSTR is the modelled dust Angstrom parameter, not a direct ground-based total-aerosol AE measurement.",
  "The UTC_Time swath mapping is an inferred crosswalk, not an official native lineage field.",
  "Same-calendar-date A1 products are not guaranteed simultaneous; clock differences modulo 24 hours are not absolute elapsed-time differences.",
  "A1 DNB_At_Sensor_Radiance contains extreme high values and lacks a valid_max attribute; robust medians/MAE are preferred to RMSE.",
  "LAADS support ticket 116452 remains unresolved; additional VNP35_L2/VJ135_L2 files were not acquired."]}
OUT.mkdir(parents=False,exist_ok=False)
(OUT/"researcher_guidance_execution_summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding="utf-8")
md=["# Researcher-guided aerosol and source-swath analysis — 10 December 2026","","## What the researchers asked us to do",
 "- Robert C. Levy recommended Deep Blue for arid environments, comparison with Dark Target where possible, AOD/Angstrom information, and previous/event/next-day aerosol context.",
 "- Zhuosen Wang confirmed that intermediate processing files are unavailable and there is no explicit per-pixel source-swath lineage field; he recommended inferring swath association from UTC_Time and the six-minute L1B granule filenames.",
 "",
 "## What was executed",
 "- 32 VIIRS aerosol files (Deep Blue and Dark Target, two platforms, eight dates) verified and analyzed.",
 "- 29 AERONET point/time collocations from six regional stations checked; all stations are outside Syria and AOD500 was compared with AOD550 without spectral adjustment.",
 "- MERRA-2 hourly context for previous/event/next-day windows on the eight selected dates.",
 "- MERRA-2 monthly aerosol product M2TMNXAER.5.12.4 acquired through authenticated CMR DAP4 for all 29 months (2023-01 through 2025-05), six dust variables, 59 Syria grid-cell centres; spatial subsets only, not full global granules.",
 "- UTC_Time-to-swath inference and L2G Granule-index comparison completed for 16 A1 granules across 2026-10-17 to 2026-10-20, two tiles and two platforms.",
 "",
 "## Main findings",
 "",
 "### Dust and monthly radiance residual",
 f"- MERRA-2 dust AOT DUEXTTAU: all-valid bias Spearman rho={monthly['all_valid_bias_noaa20_minus_snpp']['DUEXTTAU_area_weighted_mean']['levels']['spearman_rho']:.3f} (p={monthly['all_valid_bias_noaa20_minus_snpp']['DUEXTTAU_area_weighted_mean']['levels']['spearman_p']:.3f}); strict bias rho={monthly['strict_interior_qa0_same_lwm_bias_noaa20_minus_snpp']['DUEXTTAU_area_weighted_mean']['levels']['spearman_rho']:.3f} (p={monthly['strict_interior_qa0_same_lwm_bias_noaa20_minus_snpp']['DUEXTTAU_area_weighted_mean']['levels']['spearman_p']:.3f}). First differences are also near zero.",
 f"- DUANGSTR has a moderate raw-level association (rho={monthly['all_valid_bias_noaa20_minus_snpp']['DUANGSTR_area_weighted_mean']['levels']['spearman_rho']:.3f}; strict={monthly['strict_interior_qa0_same_lwm_bias_noaa20_minus_snpp']['DUANGSTR_area_weighted_mean']['levels']['spearman_rho']:.3f}), but first differences and month-of-year anomalies are weak; after seasonal/dust/snow controls, partial rank rho is {season['all_valid_bias_noaa20_minus_snpp']['DUANGSTR']['partial_spearman_season_dust_snow']['partial_rank_r']:.3f} (approx p={season['all_valid_bias_noaa20_minus_snpp']['DUANGSTR']['partial_spearman_season_dust_snow']['approx_p']:.3f}) and {season['strict_interior_qa0_same_lwm_bias_noaa20_minus_snpp']['DUANGSTR']['partial_spearman_season_dust_snow']['partial_rank_r']:.3f} (approx p={season['strict_interior_qa0_same_lwm_bias_noaa20_minus_snpp']['DUANGSTR']['partial_spearman_season_dust_snow']['approx_p']:.3f}).",
 "- PM2.5 dust AOT share has a raw level association, but it disappears after seasonal/dust/snow controls and is absent in month-to-month first differences.",
 "- Conclusion: dust loading does not explain the national monthly radiance residual in this 29-month test. Dust-size seasonality remains a candidate association, not a causal finding.",
 "",
 "### Eight-date event-scale aerosol check",
 f"- Deep Blue dust-type share co-varied with MERRA-2 event-day DUEXTTAU (Spearman rho={ev['event_DUEXTTAU_daily_mean']['spearman_r']:.3f}, n=8) and MCD19A2 dust screen (rho={ev['mcd19_8day_dust_best_share_pct']['spearman_r']:.3f}, n=8). This is event-level corroboration in a targeted sample, not causal proof.",
 f"- The Syria-wide Deep Blue cross-platform AOD bias was positive on {a['deepblue_near_simultaneous_cross_platform_6km']['positive_bias_dates']}/8 dates (median date bias {a['deepblue_near_simultaneous_cross_platform_6km']['median_date_bias']:+.3f}), but the offset itself did not track event DUEXTTAU or Deep Blue dust share.",
 f"- AERONET: {a['aeronet']['valid_collocations']} collocations, {len(a['aeronet']['sites'])} stations outside Syria; overall bias {a['aeronet']['all']['bias']:+.4f}, MAE {a['aeronet']['all']['mae']:.4f}, r={a['aeronet']['all']['pearson_r']:.3f}. Wavelength mismatch remains.",
 "- Upstream L1 version/LUT differs by platform; this is a material processing confounder.",
 "",
 "### UTC_Time and source-swath inference",
 f"- All valid UTC_Time/Granule-index records in the 16 A1 granules matched exactly one L1B six-minute interval; there were zero unmatched assignments.",
 f"- L2G Granule index disagreed with UTC-inferred swath on {sum(x['mismatch_counts_by_platform'].values()):,} records out of {sum(x['valid_utc_counts_by_platform'].values()):,} valid platform-cell records ({x['combined_mismatch_rate_pct']:.3f}% combined). SNPP rate {x['mismatch_rate_pct_by_platform']['SNPP']:.3f}%; NOAA-20 rate {x['mismatch_rate_pct_by_platform']['NOAA20']:.3f}%.",
 "- All disagreements were concentrated in three file/tile cases and represented a six-minute slot difference (L2G 23:36 versus UTC-inferred 23:42).",
 "- The radiance-residual direction was not consistent across those mismatch clusters: the SNPP-only cluster had almost no median shift versus agreement cells (+0.008), while two NOAA-20 clusters were modestly more negative (−0.051 and −0.042). These are descriptive same-calendar-date A1 residuals, not guaranteed simultaneous pairs.",
 "",
 "## Decision",
 "- Dust screening: CLOSED AT CURRENT EVIDENCE LEVEL WITH LIMITATIONS.",
 "- Do not apply a platform correction factor and do not attribute the national monthly radiance bias to dust.",
 "- UTC_Time swath inference: COMPLETED AS AN INFERRED CROSSWALK; native lineage remains unavailable.",
 "- LAADS access: OPEN — ticket 116452 has only an automated acknowledgement; VNP35_L2/VJ135_L2 were not downloaded.",
 "- No production data were changed. New outputs and scripts were written only under outputs/new_study_2026 and scripts.",
 "",
 "## Remaining blockers",
 "- Technical resolution of LAADS ticket 116452 if VNP35_L2/VJ135_L2 are still required for the final source-lineage chain.",
 "- Native per-pixel swath lineage cannot be proven from current Black Marble outputs; UTC_Time plus L1B filenames is an independent inference.",
 "- Regional AERONET stations do not provide in-country Syria validation.",
 "",
 "## Output locations",
 "- aerosol_8date_deepblue_darktarget_analysis_20261210/README_ADDENDUM.md",
 "- merra2_monthly_dust_29months_20261210/README.md",
 "- merra2_duangstr_seasonality_control_20261210/README_SEASONALITY_ADJUSTED.md",
 "- utc_swath_inference_20261210_v3/README.md",
 "- utc_swath_mismatch_radiance_stratification_20261210_v4/README.md"]
(OUT/"README.md").write_text("\n".join(md)+"\n",encoding="utf-8")
print(json.dumps({"out":str(OUT),"status":summary["status"],"months":len(m["months"]),"aerosol_files":32,
 "aeronet_collocations":a["aeronet"]["valid_collocations"],"utc_mismatch_rate":x["combined_mismatch_rate_pct"],
 "dust_aot_spearman":monthly["all_valid_bias_noaa20_minus_snpp"]["DUEXTTAU_area_weighted_mean"]["levels"]["spearman_rho"],
 "duangstr_partial":season["all_valid_bias_noaa20_minus_snpp"]["DUANGSTR"]["partial_spearman_season_dust_snow"]},ensure_ascii=False))

