from __future__ import annotations
import csv,datetime as dt,json,re
from pathlib import Path
import h5py,numpy as np
from shapely.geometry import shape
from rasterio.features import rasterize
from rasterio.transform import from_origin
ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
BASE=ROOT/"data/raw/new_study_2026"
A1_ROOT=BASE/"upstream_a1_daily"
L1B_MANIFEST=BASE/"upstream_l1b_dnb_swaths/UPSTREAM_L1B_DNB_SWATH_ACQUISITION_MANIFEST_OCT17_20.json"
BOUNDARY=BASE/"boundaries/geoBoundaries-SYR-ADM0.geojson"
OUT=ROOT/"outputs/new_study_2026/utc_swath_mismatch_radiance_stratification_20261210_v4"
BASE_DF="HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"
def safe_attr(v):
 if isinstance(v,bytes):return v.decode("utf-8","replace")
 if isinstance(v,np.ndarray):return v.item() if v.size==1 else v.tolist()
 return v
def metric(v):
 a=np.asarray(v,float);a=a[np.isfinite(a)]
 if not len(a):return {"n":0}
 return {"n":int(len(a)),"mean":float(np.mean(a)),"median":float(np.median(a)),
  "mae":float(np.mean(np.abs(a))),"rmse":float(np.sqrt(np.mean(a*a))),
  "p95_abs":float(np.percentile(np.abs(a),95)),"share_negative_pct":float(100*np.mean(a<0)),
  "share_positive_pct":float(100*np.mean(a>0))}
def load(path,day,platform,l1b_names,geom):
 with h5py.File(path,"r") as f:
  g=f[BASE_DF]
  rad=np.asarray(g["DNB_At_Sensor_Radiance"],float)
  fill=float(np.asarray(g["DNB_At_Sensor_Radiance"].attrs["_FillValue"]).ravel()[0])
  utc=np.asarray(g["UTC_Time"],float)
  gran=np.asarray(g["Granule"],int)
  cloud=np.asarray(g["QF_Cloud_Mask"],int)
  qfdnb=np.asarray(g["QF_DNB"],int)
  lat_edges=np.asarray(g["lat"],float);lon_edges=np.asarray(g["lon"],float)
  meta={k:safe_attr(f.attrs.get(k)) for k in ["InputPointer","InputPointer_L2G_DNB","InputPointer_DNB"]}
  sm=safe_attr(f["HDFEOS INFORMATION/StructMetadata.0"][()])
  if isinstance(sm,bytes):sm=sm.decode("ascii","ignore")
  ul=re.search(r"UpperLeftPointMtrs=\(([-0-9.]+),([-0-9.]+)\)",sm)
  lr=re.search(r"LowerRightMtrs=\(([-0-9.]+),([-0-9.]+)\)",sm)
  if not ul or not lr:raise RuntimeError(f"Grid bounds missing {path.name}")
  xmin,ymax=map(float,ul.groups());xmax,ymin=map(float,lr.groups())
  xmin/=1e6;xmax/=1e6;ymin/=1e6;ymax/=1e6
  dx=(xmax-xmin)/2400;dy=(ymax-ymin)/2400
  if abs(dx-1/240)>1e-8 or abs(dy-1/240)>1e-8:raise RuntimeError(f"Unexpected grid spacing {path.name}")
  syria=rasterize([(geom,1)],out_shape=(2400,2400),transform=from_origin(xmin,ymax,dx,dy),
   fill=0,all_touched=False,dtype="uint8").astype(bool)
  l1b_product="VNP02DNB" if platform=="SNPP" else "VJ102DNB"
  l1b_files=sorted(set(re.findall(rf"{l1b_product}\.A\d{{7}}\.\d{{4}}\.\d{{3}}\.\d+\.nc",str(meta["InputPointer"]))))
  if not l1b_files:raise RuntimeError(f"No {l1b_product} source pointers in {path.name}")
  missing=[x for x in l1b_files if x not in l1b_names]
  if missing:raise RuntimeError(f"Source L1B file not in verified manifest: {missing}")
  swaths=[]
  for name in l1b_files:
   m=re.search(r"\.A(\d{7})\.(\d{4})\.",name);doy,hhmm=m.groups()
   start_date=dt.datetime.strptime(doy,"%Y%j").date()
   start=(start_date-day).days*1440+int(hhmm[:2])*60+int(hhmm[2:])
   swaths.append((name,hhmm,start))
  l2g_slots=re.findall(r"\.A\d{7}\.h\d{2}v\d{2}\.(\d{4})\.C2\.hdf",str(meta["InputPointer_L2G_DNB"]))
  if not l2g_slots:raise RuntimeError(f"No L2G slots in {path.name}")
  valid=syria&np.isfinite(utc)&(utc>=0)&(utc<24)&(gran>=0)&(gran<len(l2g_slots))&(gran!=255)
  times=utc[valid]*60
  labels=np.full(times.size,-1,dtype=np.int16);hits=np.zeros(times.size,dtype=np.uint8)
  for i,(_,hhmm,start) in enumerate(swaths):
   delta=times-start;mask=(delta>=0)&(delta<6)
   labels[mask]=i;hits[mask]+=1
  inferred=np.array([swaths[i][1] if i>=0 else "" for i in labels],dtype=object)
  gran_valid=gran[valid].astype(int)
  l2g=np.asarray(l2g_slots,dtype=object)[gran_valid]
  exact=hits==1
  mismatch=exact&(inferred!=l2g)
  unmatched=~exact
  mismatch_mask=np.zeros((2400,2400),bool);unmatched_mask=np.zeros((2400,2400),bool);valid_mask=np.zeros((2400,2400),bool)
  mismatch_mask[valid]=mismatch;unmatched_mask[valid]=unmatched;valid_mask[valid]=True
  qa_valid=syria&np.isfinite(rad)&(rad!=fill)&(rad>=0)
  cloud_valid=cloud!=65535
  confidence=(cloud>>6)&3;quality=(cloud>>4)&3;snow=(cloud>>10)&1
  dayflag=cloud&1;landwater=(cloud>>1)&7
  clear_land_nosnow=qa_valid&cloud_valid&np.isin(confidence,[0,1])&(quality>=2)&(snow==0)&(dayflag==0)&np.isin(landwater,[0,1])
  strict_clear=qa_valid&cloud_valid&(confidence==0)&(quality==3)&(snow==0)&(dayflag==0)&np.isin(landwater,[0,1])
  return {"path":path,"rad":rad,"fill":fill,"utc":utc,"gran":gran,"cloud":cloud,"qfdnb":qfdnb,
   "syria":syria,"valid_utc":valid_mask,"mismatch":mismatch_mask,"unmatched":unmatched_mask,
   "qa_valid":qa_valid,"clear_land_nosnow":clear_land_nosnow,"strict_clear":strict_clear,
   "lat_edges":lat_edges,"lon_edges":lon_edges,"meta":meta,"l1b_files":l1b_files,"l2g_slots":l2g_slots,
   "inferred_slots":sorted(set(inferred[exact].tolist())),"mismatch_count":int(mismatch.sum()),
   "valid_utc_count":int(valid.sum()),"unmatched_count":int(unmatched.sum()),
   "cloud_confidence":confidence,"cloud_quality":quality,"snow":snow,"dayflag":dayflag,"landwater":landwater}
def main():
 if OUT.exists():raise FileExistsError(OUT)
 l1m=json.loads(L1B_MANIFEST.read_text(encoding="utf-8"))
 if l1m.get("status")!="COMPLETE_VERIFIED":raise RuntimeError("L1B manifest not COMPLETE_VERIFIED")
 l1b_names={x["file"] for x in l1m["files"] if x.get("status")=="VERIFIED"}
 geom=shape(json.loads(BOUNDARY.read_text(encoding="utf-8"))["features"][0]["geometry"])
 pairs=[];file_rows=[];paired_values=[];mismatch_totals={"SNPP":0,"NOAA20":0};valid_totals={"SNPP":0,"NOAA20":0}
 for date in ["2026-10-17","2026-10-18","2026-10-19","2026-10-20"]:
  day=dt.date.fromisoformat(date)
  for tile in ["h21v05","h22v05"]:
   files={}
   for sat,product in [("SNPP","VNP46A1"),("NOAA20","VJ146A1")]:
    folder=A1_ROOT/day.strftime("%Y_%m_%d")
    hits=list(folder.glob(f"{product}.A{day:%Y%j}.{tile}.002.*.h5"))
    if len(hits)!=1:raise RuntimeError(f"Expected one {product} {date} {tile}, found {len(hits)}")
    files[sat]=load(hits[0],day,sat,l1b_names,geom)
    q=files[sat];mismatch_totals[sat]+=q["mismatch_count"];valid_totals[sat]+=q["valid_utc_count"]
    file_rows.append({"date":date,"tile":tile,"satellite":sat,"file":hits[0].name,
     "valid_utc_syria_cells":q["valid_utc_count"],"utc_vs_l2g_slot_mismatch_cells":q["mismatch_count"],
     "unmatched_cells":q["unmatched_count"],"mismatch_pct":100*q["mismatch_count"]/max(1,q["valid_utc_count"]),
     "utc_inferred_slots":";".join(q["inferred_slots"]),"l2g_slots":";".join(q["l2g_slots"]),
     "l1b_input_pointers":";".join(q["l1b_files"])})
   sn=files["SNPP"];no=files["NOAA20"]
   if not np.allclose(sn["lat_edges"],no["lat_edges"],atol=1e-10) or not np.allclose(sn["lon_edges"],no["lon_edges"],atol=1e-10):
    raise RuntimeError(f"SNPP/NOAA20 A1 grid mismatch {date} {tile}")
   both_valid=sn["qa_valid"]&no["qa_valid"]
   both_clear=sn["clear_land_nosnow"]&no["clear_land_nosnow"]
   both_strict=sn["strict_clear"]&no["strict_clear"]
   both_time=sn["valid_utc"]&no["valid_utc"]
   groups={
    "both_agree":both_time&~sn["mismatch"]&~no["mismatch"],
    "snpp_only_mismatch":both_time&sn["mismatch"]&~no["mismatch"],
    "noaa20_only_mismatch":both_time&~sn["mismatch"]&no["mismatch"],
    "both_mismatch":both_time&sn["mismatch"]&no["mismatch"],
    "not_jointly_time_valid":~both_time|sn["unmatched"]|no["unmatched"]}
   for group,mask in groups.items():
    for quality_name,quality_mask in [("all_valid_radiance",both_valid),("clear_land_nonsnow",both_clear),("strict_clear_land_nonsnow",both_strict)]:
     use=mask&quality_mask
     residual=(no["rad"]-sn["rad"])[use]
     row={"date":date,"tile":tile,"group":group,"quality_subset":quality_name,**metric(residual)}
     row["SNPP_mean_radiance"]=float(np.mean(sn["rad"][use])) if use.any() else None
     row["NOAA20_mean_radiance"]=float(np.mean(no["rad"][use])) if use.any() else None
     clock_delta=((no["utc"][use]-sn["utc"][use]+12.0)%24.0)-12.0 if use.any() else np.asarray([])
     row["mean_clock_difference_modulo_24_minutes"]=float(np.nanmean(clock_delta)*60) if use.any() else None
     row["median_clock_difference_modulo_24_minutes"]=float(np.nanmedian(clock_delta)*60) if use.any() else None
     pairs.append(row)
   status=np.full((2400,2400),"both_agree",dtype=object)
   status[groups["snpp_only_mismatch"]]="snpp_only_mismatch"
   status[groups["noaa20_only_mismatch"]]="noaa20_only_mismatch"
   status[groups["both_mismatch"]]="both_mismatch"
   status[groups["not_jointly_time_valid"]]="not_jointly_time_valid"
   mask=both_valid&(status!="both_agree")
   rr,cc=np.where(mask)
   for r,c in zip(rr,cc):
    paired_values.append({"date":date,"tile":tile,"row":int(r),"col":int(c),"group":status[r,c],
     "SNPP_radiance":float(sn["rad"][r,c]),"NOAA20_radiance":float(no["rad"][r,c]),
     "NOAA20_minus_SNPP":float(no["rad"][r,c]-sn["rad"][r,c]),
     "SNPP_UTC_Time":float(sn["utc"][r,c]),"NOAA20_UTC_Time":float(no["utc"][r,c]),
     "SNPP_Granule_index":int(sn["gran"][r,c]),"NOAA20_Granule_index":int(no["gran"][r,c]),
     "SNPP_cloud_mask":int(sn["cloud"][r,c]),"NOAA20_cloud_mask":int(no["cloud"][r,c])})
 OUT.mkdir(parents=False,exist_ok=False)
 def write(name,rows):
  if not rows:return
  with (OUT/name).open("x",encoding="utf-8",newline="") as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 write("utc_swath_mismatch_platform_residual_strata_4date_2tile.csv",pairs)
 write("utc_swath_mismatch_per_file_counts.csv",file_rows)
 write("utc_swath_mismatch_pixel_residuals.csv",paired_values)
 summary={"status":"COMPLETED_READ_ONLY_MISMATCH_RESIDUAL_STRATIFICATION","period":"2026-10-17_to_2026-10-20",
  "paired_date_tile_strata":8,"per_file":file_rows, "mismatch_counts_by_platform":mismatch_totals,"valid_utc_counts_by_platform":valid_totals,
  "mismatch_rate_pct_by_platform":{k:100*mismatch_totals[k]/max(1,valid_totals[k]) for k in mismatch_totals},
  "combined_mismatch_rate_pct":100*sum(mismatch_totals.values())/max(1,sum(valid_totals.values())),
  "residual_strata":pairs,
  "method":"Reconstructed the UTC_Time six-minute source-swath inference exactly as in the v2 crosswalk script. Per-pixel UTC-inferred L1B start HHMM was compared with the L2G Granule index mapped through InputPointer_L2G_DNB. Cross-platform A1 DNB_At_Sensor_Radiance residual is NOAA20 minus SNPP on the identical A1 grid cell. Residuals are stratified by whether each platform's Granule index agrees with the UTC-inferred swath.",
  "quality_subsets":{"all_valid_radiance":"Both platforms finite, non-fill, non-negative DNB_At_Sensor_Radiance.",
   "clear_land_nonsnow":"Both platforms have valid cloud-mask; confidence 0/1; cloud quality 2/3; land class 0/1; night; no snow.",
   "strict_clear_land_nonsnow":"Both platforms have valid cloud-mask; confident clear; high cloud quality; land class 0/1; night; no snow."},
  "limitations":["A1 DNB_At_Sensor_Radiance is upstream daily-grid radiance, not the monthly composite residual itself.",
   "The six-minute inferred source slot is a time-based association, not a native per-pixel L1B lineage ID.",
   "Only two dates and two tiles are included; do not generalize to all months.",
   "Mismatched pixels are a small selected subset; group comparisons are descriptive and no causal inference is made.",
   "No correction factor or production data were changed."]}
 (OUT/"utc_swath_mismatch_residual_stratification_summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding="utf-8")
 md=["# UTC-swath mismatch versus cross-platform A1 radiance residual — 19–20 October 2026","",
 "- Residual: NOAA-20 minus Suomi-NPP A1 DNB_At_Sensor_Radiance at the same grid cell.",
 "- These are same-calendar-date A1 product pairs, not guaranteed same-night or simultaneous observations. UTC clock differences below are modulo 24 hours; they are not absolute elapsed-time differences.",
 "- A mismatch means the A1 Granule index points to a different L2G source slot than the six-minute L1B swath inferred from per-pixel UTC_Time.",
 "- The three quality subsets are defined in the summary JSON.",
 "- Radiance has no valid_max attribute and contains extreme high values; interpret median and MAE ahead of mean/RMSE.","",
 "## File-level mismatch counts","","| Date | Tile | Platform | Valid UTC cells | Mismatch cells | Mismatch % |","|---|---|---|---:|---:|---:|"]
 for x in file_rows:md.append(f"| {x['date']} | {x['tile']} | {x['satellite']} | {x['valid_utc_syria_cells']:,} | {x['utc_vs_l2g_slot_mismatch_cells']:,} | {x['mismatch_pct']:.3f}% |")
 md += ["","## Residual by mismatch group","","| Date | Tile | Group | Quality subset | n | Mean NOAA20−SNPP | Median | MAE | Share negative |",
 "|---|---|---|---|---:|---:|---:|---:|---:|"]
 for x in pairs:
  md.append(f"| {x['date']} | {x['tile']} | {x['group']} | {x['quality_subset']} | {x.get('n',0)} | {x.get('mean',float('nan')):.4f} | {x.get('median',float('nan')):.4f} | {x.get('mae',float('nan')):.4f} | {x.get('share_negative_pct',float('nan')):.1f}% |")
 md += ["","## Interpretation","","This diagnostic tests whether the six-minute UTC/Granule-index disagreement is concentrated in pixels with unusual cross-platform radiance residuals. The A1 residual is upstream daily-grid radiance, not the 29-month monthly bias product. The two daily product files can select observations at different UTC dates/times; modulo-24 clock differences do not establish same-night pairing. Treat group differences as descriptive, especially where mismatch groups have small counts.","",
 "Raw inputs were read only. No source data or production outputs were modified."]
 (OUT/"README.md").write_text("\n".join(md)+"\n",encoding="utf-8")
 print(json.dumps({"out":str(OUT),"status":summary["status"],"mismatch_counts":mismatch_totals,"valid_counts":valid_totals,"strata":pairs},ensure_ascii=False))
if __name__=="__main__":main()

