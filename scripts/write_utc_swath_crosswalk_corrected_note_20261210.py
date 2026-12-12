import json,csv,hashlib
from pathlib import Path
import h5py
ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
BASE=ROOT/"data/raw/new_study_2026"
SRC=ROOT/"outputs/new_study_2026/utc_swath_inference_20261210_v2"
OUT=ROOT/"outputs/new_study_2026/utc_swath_inference_20261210_v3"
if OUT.exists():raise FileExistsError(OUT)
s=json.loads((SRC/"A1_UTC_TIME_TO_SWATH_INFERENCE_OCT17_20_20261210.json").read_text(encoding="utf-8"))
mismatch=[
 {"date":"2026-10-19","product":"VNP46A1","tile":"h21v05","l1b_inferred_start":"2342","l2g_granule_index_slot":"2336","offset_minutes":6,"cells":98515},
 {"date":"2026-10-20","product":"VJ146A1","tile":"h21v05","l1b_inferred_start":"2342","l2g_granule_index_slot":"2336","offset_minutes":6,"cells":22326},
 {"date":"2026-10-20","product":"VJ146A1","tile":"h22v05","l1b_inferred_start":"2342","l2g_granule_index_slot":"2336","offset_minutes":6,"cells":10443}]
l1b=BASE/"upstream_l1b_dnb_swaths"
meta_files=["VNP02DNB.A2026292.2336.002.2026293063853.nc","VNP02DNB.A2026292.2342.002.2026293063846.nc","VJ102DNB.A2026293.2336.021.2026294050749.nc","VJ102DNB.A2026293.2342.021.2026294050741.nc"]
source_meta=[]
for name in meta_files:
 p=next(l1b.rglob(name))
 with h5py.File(p,"r") as f:
  source_meta.append({"file":name,"time_coverage_start":str(f.attrs.get("time_coverage_start")),"time_coverage_end":str(f.attrs.get("time_coverage_end")),"orbit_number":str(f.attrs.get("orbit_number")),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
OUT.mkdir(parents=False,exist_ok=False)
with (OUT/"l1b_vs_l2g_index_mismatch_groups.csv").open("x",encoding="utf-8",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(mismatch[0]));w.writeheader();w.writerows(mismatch)
tot=s["totals"]
report={"audit":"Corrected interpretation of Black Marble UTC_Time to source-swath crosswalk","date":"2026-12-10","status":"PASS_UNIQUE_TIME_BASED_SWATH_INFERENCE_WITH_LOCALIZED_L2G_INDEX_DISCREPANCY",
 "scope":{"a1_granules":16,"dates":["2026-10-17","2026-10-20"],"syria_valid_utc_cells":tot["syria_valid_utc_cells"],"l1b_swaths_in_verified_manifest":39,"exact_syria_mask":"geoBoundaries-SYR-ADM0 pixel-centre rasterization; all_touched=False"},
 "time_based_inference":{"method":"For each valid Syria pixel, compare UTC_Time decimal hours with the six-minute interval [filename HHMM, HHMM+6 min) for L1B VNP02DNB/VJ102DNB candidates listed in that A1 granule InputPointer.","cells_matched_to_exactly_one_l1b_swath":tot["cells_matched_to_exactly_one_six_minute_swath"],"unmatched_cells":tot["unmatched_cells"],"multiple_matches":tot["multiple_swath_matches"],"unique_match_share_pct":tot["match_share_pct"]},
 "granule_index_comparison":{"comparable_cells":tot["granule_index_comparable_cells"],"same_hhmm_as_inferred_l1b_swath":tot["granule_index_same_slot_as_utc_inferred_swath"],"agreement_pct":tot["granule_index_slot_agreement_pct"],"mismatch_cells":tot["granule_index_comparable_cells"]-tot["granule_index_same_slot_as_utc_inferred_swath"],"mismatch_pct":100*(tot["granule_index_comparable_cells"]-tot["granule_index_same_slot_as_utc_inferred_swath"])/tot["granule_index_comparable_cells"],"all_mismatch_offsets_are_exactly_six_minutes":sum(x["cells"] for x in mismatch)==tot["granule_index_comparable_cells"]-tot["granule_index_same_slot_as_utc_inferred_swath"],"mismatch_groups":mismatch},
 "raw_l1b_time_coverage_verification":source_meta,"interpretation":["The researcher-recommended UTC_Time plus VNP02DNB/VJ102DNB filename method assigns every valid Syria pixel in this four-day sample to exactly one six-minute L1B swath interval.","The Granule index is not interchangeable with the inferred L1B source-swath ID: 131,284 cells (1.564%) select L2G slot 2336 while their UTC_Time falls inside the L1B 2342 interval.","The 2336 and 2342 L1B files have adjacent, verified six-minute coverage windows. The offset is not a time-zone or file-name parsing error.","The scientist confirmed that no explicit per-pixel source lineage layer exists and intermediate processing files are unavailable. Therefore the mismatch cause cannot be resolved from these local products alone; do not label it a product error or claim full lineage.","Treat UTC_Time-derived L1B swath as an inferred association, and retain the L2G Granule-index discrepancy as an explicit unresolved limitation."],
 "source_artifacts":{"base_crosswalk_json":{"path":str((SRC/"A1_UTC_TIME_TO_SWATH_INFERENCE_OCT17_20_20261210.json").relative_to(ROOT)),"sha256":sha(SRC/"A1_UTC_TIME_TO_SWATH_INFERENCE_OCT17_20_20261210.json")},"base_crosswalk_csv":{"path":str((SRC/"A1_UTC_TIME_TO_SWATH_INFERENCE_OCT17_20_20261210.csv").relative_to(ROOT)),"sha256":sha(SRC/"A1_UTC_TIME_TO_SWATH_INFERENCE_OCT17_20_20261210.csv")}},
 "preservation":{"raw_inputs_modified":False,"production_outputs_modified":False,"radiance_values_corrected":False}}
(OUT/"utc_swath_inference_corrected_summary_20261210.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
md=["# Black Marble UTC_Time to L1B source-swath inference — corrected audit note","","## Result",
f"- 16 A1 granules; {tot['syria_valid_utc_cells']:,} valid Syria cells.",
f"- UTC_Time matched every cell to exactly one six-minute L1B swath interval: {tot['cells_matched_to_exactly_one_six_minute_swath']:,}/{tot['syria_valid_utc_cells']:,} (100%).",
"- No unmatched cells; no multiple matches.",
f"- Granule-index cross-check: {tot['granule_index_same_slot_as_utc_inferred_swath']:,}/{tot['granule_index_comparable_cells']:,} agree ({tot['granule_index_slot_agreement_pct']:.3f}%).",
f"- Unresolved L2G index offset: {tot['granule_index_comparable_cells']-tot['granule_index_same_slot_as_utc_inferred_swath']:,} cells ({100*(tot['granule_index_comparable_cells']-tot['granule_index_same_slot_as_utc_inferred_swath'])/tot['granule_index_comparable_cells']:.3f}%).",
"","## Exact mismatch pattern","","| Date | A1 product | Tile | UTC-inferred L1B slot | Granule-index L2G slot | Offset | Cells |","|---|---|---|---:|---:|---:|---:|"]
for x in mismatch:md.append(f"| {x['date']} | {x['product']} | {x['tile']} | {x['l1b_inferred_start']} | {x['l2g_granule_index_slot']} | {x['offset_minutes']} min | {x['cells']:,} |")
md += ["","All 131,284 mismatches are the same six-minute pattern: UTC_Time maps the cell to L1B swath 2342, while the A1 Granule index selects L2G slot 2336.","","## Raw L1B time-coverage confirmation","","| L1B file | time_coverage_start | time_coverage_end |","|---|---|---|"]
for x in source_meta:md.append(f"| {x['file']} | {x['time_coverage_start']} | {x['time_coverage_end']} |")
md += ["","The 2336 and 2342 files are adjacent six-minute intervals. This rules out a simple parsing or UTC offset error.","","## Scientific interpretation","","Following Zhuosen Wang's guidance, UTC_Time plus the HHMM in the VNP02DNB/VJ102DNB filename gives a complete, unique inferred L1B swath association for this sample. It is not a native lineage ID.","","The Granule index is not a direct substitute for the inferred L1B swath. Because Wang confirmed that no explicit per-pixel source-lineage layer exists and intermediate files are unavailable, the 1.564% six-minute offset remains unresolved. It may reflect L2G input/aggregation semantics, but the available metadata cannot prove that explanation. It is not classified as a product defect.","","No raw files or production outputs were modified; no correction factor was applied."]
(OUT/"README.md").write_text("\n".join(md)+"\n",encoding="utf-8")
print(json.dumps({"out":str(OUT),"status":report["status"],"time_based_inference":report["time_based_inference"],"granule_index":report["granule_index_comparison"]},ensure_ascii=False))

