from __future__ import annotations
import json,csv,datetime as dt
from pathlib import Path
import numpy as np,pandas as pd,h5py
from shapely.geometry import shape
from shapely import contains_xy
from scipy.spatial import cKDTree
from scipy.stats import pearsonr,spearmanr

ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
DATA=ROOT/"data/raw/aerosol/viirs_deepblue_darktarget_8date_20250407_20250528_20261210"
BOUNDARY=ROOT/"data/raw/new_study_2026/boundaries/geoBoundaries-SYR-ADM0.geojson"
PAIRSEL=ROOT/"outputs/new_study_2026/aerosol_8date_granule_selection_matched_20261210/matched_pairs.json"
MCD=ROOT/"data/readiness/project_closure_2026_11/mcd19a2_syria_116date_dust_model_screen_2023_2025_20261207/mcd19a2_syria_daily_dust_model_screen_116_dates.csv"
AERONET=ROOT/"data/raw/aeronet_sda20_all_points_eastern_med_2025_04_05/aeronet_sda20_all_points_2025_04_05.csv"
MERRA=ROOT/"outputs/new_study_2026/merra2_8date_3day_context_20261210/merra2_syria_event_previous_next_comparison_8events.csv"
MERRA_AE=ROOT/"outputs/new_study_2026/merra2_8date_duangstr_3day_context_20261210/merra2_duangstr_event_previous_next_comparison_8events.csv"
OUT=ROOT/"outputs/new_study_2026/aerosol_8date_deepblue_darktarget_analysis_20261210"
EARTH=6371.0088

def xyz(lat,lon):
 la=np.deg2rad(lat);lo=np.deg2rad(lon)
 return np.column_stack((np.cos(la)*np.cos(lo),np.cos(la)*np.sin(lo),np.sin(la)))
def km(chord):return 2*EARTH*np.arcsin(np.minimum(1,np.asarray(chord)/2))
def scaled(ds):
 raw=np.asarray(ds,dtype=np.float64)
 sf=float(np.asarray(ds.attrs.get("scale_factor",1)).ravel()[0])
 off=float(np.asarray(ds.attrs.get("add_offset",0)).ravel()[0])
 fill=float(np.asarray(ds.attrs.get("_FillValue",-9999)).ravel()[0])
 return raw*sf+off,raw,fill,sf,off
def attrs_text(f,keys):
 out={}
 for k in keys:
  if k in f.attrs:
   v=f.attrs[k];out[k]=v.decode("utf-8","replace") if isinstance(v,bytes) else str(v)
 return out
def stats(a):
 a=np.asarray(a,dtype=float);a=a[np.isfinite(a)]
 if not len(a):return {"n":0,"median":None,"p95":None,"mean":None}
 return {"n":int(len(a)),"median":float(np.median(a)),"p95":float(np.percentile(a,95)),"mean":float(np.mean(a))}
def metrics(a,b,distances,extra_a=None,extra_b=None):
 a=np.asarray(a,float);b=np.asarray(b,float);d=np.asarray(distances,float);n=len(a)
 if not n:return {"n":0}
 e=b-a
 out={"n":n,"a_median":float(np.median(a)),"b_median":float(np.median(b)),
  "bias_b_minus_a":float(np.mean(e)),"mae":float(np.mean(np.abs(e))),
  "rmse":float(np.sqrt(np.mean(e**2))),"pearson_r":(float(pearsonr(a,b).statistic) if n>2 and np.std(a)>0 and np.std(b)>0 and np.isfinite(pearsonr(a,b).statistic) else None),
  "spearman_r":(float(spearmanr(a,b).statistic) if n>2 and np.isfinite(spearmanr(a,b).statistic) else None),
  "distance_km_median":float(np.median(d)),"distance_km_p95":float(np.percentile(d,95))}
 if extra_a is not None and extra_b is not None:
  xa=np.asarray(extra_a);xb=np.asarray(extra_b)
  out["type_code_agreement_pct"]=float(100*np.mean(xa==xb))
  out["dust_type0_agreement_pct"]=float(100*np.mean((xa==0)==(xb==0)))
 return out
def nearest_compare(a,b,a_mask,b_tree_mask,b_valid,thresholds=(3.0,6.0),compare_types=False):
 ai=np.flatnonzero(a_mask.ravel());bi=np.flatnonzero(b_tree_mask.ravel())
 if len(ai)==0 or len(bi)==0:return {str(t):{"n":0} for t in thresholds}
 tree=cKDTree(xyz(b["lat"].ravel()[bi],b["lon"].ravel()[bi]))
 chord,nn=tree.query(xyz(a["lat"].ravel()[ai],a["lon"].ravel()[ai]),k=1)
 distances=km(chord);bidx=bi[nn]
 bvalid=b_valid.ravel()[bidx]
 out={}
 for t in thresholds:
  use=(distances<=t)&bvalid
  av=a["aod"].ravel()[ai[use]];bv=b["aod"].ravel()[bidx[use]]
  extra_a=a["type"].ravel()[ai[use]] if compare_types else None
  extra_b=b["type"].ravel()[bidx[use]] if compare_types else None
  out[str(t)]=metrics(av,bv,distances[use],extra_a,extra_b)
  if use.any():
   out[str(t)]["qa3_a_n"]=int((a["qa"].ravel()[ai[use]]==3).sum())
 return out
def load_db(path,geom):
 with h5py.File(path,"r") as f:
  lat=np.asarray(f["Latitude"],float);lon=np.asarray(f["Longitude"],float)
  aod,raw,fill,sf,off=scaled(f["Aerosol_Optical_Thickness_550_Land_Best_Estimate"])
  qa=np.asarray(f["Aerosol_Optical_Thickness_QA_Flag_Land"],int)
  typ=np.asarray(f["Aerosol_Type_Land"],int)
  ae,ae_raw,ae_fill,ae_sf,ae_off=scaled(f["Angstrom_Exponent_Land_Best_Estimate"])
  alg=np.asarray(f["Algorithm_Flag_Land"],int)
  scan=np.asarray(f["Scan_Start_Time"],float)
  meta=attrs_text(f,["time_coverage_start","time_coverage_end","platform","product_version","l1_version","l1_lut_version"])
  type_long=f["Aerosol_Type_Land"].attrs.get("long_name","")
  if isinstance(type_long,bytes):type_long=type_long.decode("utf-8","replace")
  alg_long=f["Algorithm_Flag_Land"].attrs.get("long_name","")
  if isinstance(alg_long,bytes):alg_long=alg_long.decode("utf-8","replace")
  ae_long=f["Angstrom_Exponent_Land_Best_Estimate"].attrs.get("long_name","")
  if isinstance(ae_long,bytes):ae_long=ae_long.decode("utf-8","replace")
 inside=contains_xy(geom,lon,lat)&np.isfinite(lat)&np.isfinite(lon)&(lat>=-90)&(lat<=90)&(lon>=-180)&(lon<=180)
 valid_all=np.isfinite(raw)&(raw!=fill)&(aod>=0)&(aod<=5)&np.isin(qa,[2,3])
 valid=inside&valid_all
 ae_valid=valid&(ae_raw!=ae_fill)&(ae>=-.5)&(ae<=2.5)
 return {"path":path,"lat":lat,"lon":lon,"aod":aod,"qa":qa,"type":typ,"ae":ae,"alg":alg,"scan":scan,
  "inside":inside,"valid_all":valid_all,"valid":valid,"ae_valid":ae_valid,"meta":meta,
  "aod_scale":sf,"aod_fill":fill,"type_long_name":str(type_long),"algorithm_long_name":str(alg_long),"ae_long_name":str(ae_long)}
def load_dt(path,geom):
 with h5py.File(path,"r") as f:
  lat=np.asarray(f["geolocation_data/latitude"],float);lon=np.asarray(f["geolocation_data/longitude"],float)
  aod,raw,fill,sf,off=scaled(f["geophysical_data/Optical_Depth_Land_And_Ocean"])
  qa=np.asarray(f["geophysical_data/Land_Ocean_Quality_Flag"],int)
  ls=np.asarray(f["geophysical_data/Land_Sea_Flag"],int)
  typ=np.asarray(f["geophysical_data/Aerosol_Type_Land"],int)
  meta=attrs_text(f,["time_coverage_start","time_coverage_end","platform","product_version"])
  type_attrs={k:(np.asarray(v).tolist() if isinstance(v,np.ndarray) else v.decode("utf-8","replace") if isinstance(v,bytes) else v) for k,v in f["geophysical_data/Aerosol_Type_Land"].attrs.items() if k in ["valid_range","long_name"]}
 inside=contains_xy(geom,lon,lat)&np.isfinite(lat)&np.isfinite(lon)&(lat>=-90)&(lat<=90)&(lon>=-180)&(lon<=180)
 valid_raw=np.isfinite(raw)&(raw!=fill)&(aod>=-.1)&(aod<=5)
 valid_land=inside&(ls==1)&(qa==3)&valid_raw
 valid_coast=inside&(ls==2)&(qa==3)&valid_raw
 valid_ocean=inside&(ls==0)&np.isin(qa,[2,3])&valid_raw
 return {"path":path,"lat":lat,"lon":lon,"aod":aod,"qa":qa,"ls":ls,"type":typ,
  "inside":inside,"valid_land":valid_land,"valid_coast":valid_coast,"valid_ocean":valid_ocean,
  "meta":meta,"aod_scale":sf,"aod_fill":fill,"type_attrs":type_attrs}
def main():
 if OUT.exists():raise FileExistsError(OUT)
 sel=json.loads(PAIRSEL.read_text(encoding="utf-8"))["dates"]
 geom=shape(json.loads(BOUNDARY.read_text(encoding="utf-8"))["features"][0]["geometry"])
 aer=pd.read_csv(AERONET);aer["observation_datetime_utc"]=pd.to_datetime(aer["observation_datetime_utc"],utc=True)
 platform_rows=[];same_rows=[];cross_db=[];cross_dt=[];aeronet_rows=[]
 daily={}
 for day in sel:
  date=day["date"];daily[date]={}
  for sat in ["SNPP","NOAA20"]:
   dbfile=DATA/day[sat]["deepblue_v21_file"];dtfile=DATA/day[sat]["darktarget_v21_file"]
   if not dbfile.is_file() or not dtfile.is_file():raise FileNotFoundError(f"Missing selected data: {dbfile} / {dtfile}")
   db=load_db(dbfile,geom);dtp=load_dt(dtfile,geom);daily[date][sat]={"db":db,"dt":dtp}
   dbv=db["valid"];dtland=dtp["valid_land"]
   land_cells=int((dtp["inside"]&(dtp["ls"]==1)).sum())
   db_types={str(int(k)):int(v) for k,v in zip(*np.unique(db["type"][dbv],return_counts=True))}
   alg_counts={str(int(k)):int(v) for k,v in zip(*np.unique(db["alg"][dbv],return_counts=True))}
   row={"date":date,"satellite":sat,"platform_pair_time_difference_minutes":day["time_difference_minutes"],
    "deepblue_file":dbfile.name,"darktarget_file":dtfile.name,
    "deepblue_time_start":db["meta"].get("time_coverage_start"),"deepblue_time_end":db["meta"].get("time_coverage_end"),
    "darktarget_time_start":dtp["meta"].get("time_coverage_start"),"darktarget_time_end":dtp["meta"].get("time_coverage_end"),
    "deepblue_syria_cells":int(db["inside"].sum()),"deepblue_qa2_3_valid_cells":int(dbv.sum()),
    "deepblue_qa2_cells":int((dbv&(db["qa"]==2)).sum()),"deepblue_qa3_cells":int((dbv&(db["qa"]==3)).sum()),
    "deepblue_valid_share_pct":100*dbv.sum()/max(1,db["inside"].sum()),
    "deepblue_aod550_median":stats(db["aod"][dbv])["median"],"deepblue_aod550_p95":stats(db["aod"][dbv])["p95"],
    "deepblue_dust_type0_cells":int((dbv&(db["type"]==0)).sum()),
    "deepblue_dust_type0_share_pct":100*(dbv&(db["type"]==0)).sum()/max(1,dbv.sum()),
    "deepblue_aerosol_type_counts":json.dumps(db_types),"deepblue_algorithm_flag_counts":json.dumps(alg_counts),
    "deepblue_angstrom_valid_n":int(db["ae_valid"].sum()),
    "deepblue_angstrom_median":stats(db["ae"][db["ae_valid"]])["median"],
    "deepblue_angstrom_zero_share_pct":100*(db["ae_valid"]&(db["ae"]==0)).sum()/max(1,db["ae_valid"].sum()),
    "darktarget_syria_cells":int(dtp["inside"].sum()),"darktarget_land_cells":land_cells,
    "darktarget_land_qa3_valid_cells":int(dtland.sum()),
    "darktarget_land_qa3_coverage_pct":100*dtland.sum()/max(1,land_cells),
    "darktarget_coastal_qa3_valid_cells":int(dtp["valid_coast"].sum()),
    "darktarget_ocean_qa2_3_valid_cells":int(dtp["valid_ocean"].sum()),
    "darktarget_land_aod550_median":stats(dtp["aod"][dtland])["median"],
    "darktarget_land_aod550_p95":stats(dtp["aod"][dtland])["p95"],
    "db_aerosol_type_long_name":db["type_long_name"],"db_algorithm_flag_long_name":db["algorithm_long_name"],
    "db_angstrom_long_name":db["ae_long_name"],"darktarget_aerosol_type_metadata":json.dumps(dtp["type_attrs"])}
   platform_rows.append(row)
   pair=nearest_compare(db,dtp,db["valid"],dtp["inside"]&(dtp["ls"]==1),dtp["valid_land"],(3.0,6.0))
   for th,m in pair.items():
    same_rows.append({"date":date,"satellite":sat,"distance_threshold_km":float(th),**m})
   # AERONET point-level collocation: nearest valid Deep Blue pixel within 10 km and time within 15 min.
   obs=aer[aer["date"].astype(str)==date]
   epoch=dt.datetime(1993,1,1,tzinfo=dt.timezone.utc)
   valid_idx=np.flatnonzero((db["valid_all"]&np.isfinite(db["scan"])&(db["scan"]>0)).ravel())
   if len(valid_idx):
    tree=cKDTree(xyz(db["lat"].ravel()[valid_idx],db["lon"].ravel()[valid_idx]))
    for site,g in obs.groupby("site_name"):
     lat0=float(g["latitude"].median());lon0=float(g["longitude"].median())
     chord,nn=tree.query(xyz(np.array([lat0]),np.array([lon0])),k=1)
     cell=valid_idx[int(nn[0])];dist=float(km(chord[0]));ij=np.unravel_index(cell,db["lat"].shape)
     scan=epoch+dt.timedelta(seconds=float(db["scan"][ij])-37.0)
     g2=g.copy();delta=(g2["observation_datetime_utc"]-pd.Timestamp(scan)).abs()
     ix=delta.idxmin();o=g2.loc[ix];dmin=float(delta.loc[ix].total_seconds()/60)
     aeronet_rows.append({"date":date,"satellite":sat,"site":site,"site_latitude":lat0,"site_longitude":lon0,
      "nearest_valid_db_cell_distance_km":dist,"db_pixel_scan_utc":scan.isoformat(),
      "aeronet_time_utc":o["observation_datetime_utc"].isoformat(),"time_difference_minutes":dmin,
      "aeronet_aod500":float(o["total_aod_500nm"]),"aeronet_coarse_aod500":float(o["coarse_mode_aod_500nm"]),
      "aeronet_fine_aod500":float(o["fine_mode_aod_500nm"]),"deepblue_aod550":float(db["aod"][ij]),
      "deepblue_qa":int(db["qa"][ij]),"deepblue_aerosol_type":int(db["type"][ij]),
      "spatial_within_10km":dist<=10,"temporal_within_15min":dmin<=15,
      "valid_point_collocation":bool(dist<=10 and dmin<=15)})
  # Cross-platform near-simultaneous retrieval comparisons for the same date.
  sn=daily[date]["SNPP"]["db"];no=daily[date]["NOAA20"]["db"]
  for th,m in nearest_compare(sn,no,sn["valid"],no["inside"],no["valid"],(3.0,6.0),compare_types=True).items():
   cross_db.append({"date":date,"platform_time_difference_minutes":day["time_difference_minutes"],"distance_threshold_km":float(th),**m})
  sn_dt=daily[date]["SNPP"]["dt"];no_dt=daily[date]["NOAA20"]["dt"]
  for th,m in nearest_compare(sn_dt,no_dt,sn_dt["valid_land"],no_dt["inside"]&(no_dt["ls"]==1),no_dt["valid_land"],(3.0,6.0)).items():
   cross_dt.append({"date":date,"platform_time_difference_minutes":day["time_difference_minutes"],"distance_threshold_km":float(th),**m})
 # MCD19 8-day composite screen and MERRA2 72-hour context.
 mcd=pd.read_csv(MCD);mcd["date"]=mcd["date"].astype(str)
 mer=pd.read_csv(MERRA) if MERRA.is_file() else pd.DataFrame()
 mer_ae=pd.read_csv(MERRA_AE) if MERRA_AE.is_file() else pd.DataFrame()
 context=[]
 for day in sel:
  date=day["date"];p=pd.DataFrame([x for x in platform_rows if x["date"]==date])
  sn=p[p.satellite=="SNPP"].iloc[0];no=p[p.satellite=="NOAA20"].iloc[0]
  mr=mer[mer["event_date"].astype(str)==date].iloc[0].to_dict() if len(mer) and (mer["event_date"].astype(str)==date).any() else {}
  ma=mer_ae[mer_ae["event_date"].astype(str)==date].iloc[0].to_dict() if len(mer_ae) and (mer_ae["event_date"].astype(str)==date).any() else {}
  mc=mcd[mcd["date"]==date]
  mcrow=mc.iloc[0].to_dict() if len(mc) else {}
  dbcross=next((x for x in cross_db if x["date"]==date and x["distance_threshold_km"]==6.0),{})
  row={"date":date,"mcd19_8day_dust_model_best_records":mcrow.get("dust_model_best_records"),
   "mcd19_8day_strict_clear_land_best_records":mcrow.get("strict_clear_land_best_records"),
   "mcd19_8day_dust_best_share_pct":mcrow.get("dust_model_best_share_of_strict_pct"),
   "snpp_deepblue_dust_type0_share_pct":sn["deepblue_dust_type0_share_pct"],
   "noaa20_deepblue_dust_type0_share_pct":no["deepblue_dust_type0_share_pct"],
   "snpp_deepblue_aod550_median":sn["deepblue_aod550_median"],"noaa20_deepblue_aod550_median":no["deepblue_aod550_median"],
   "snpp_darktarget_land_qa3_coverage_pct":sn["darktarget_land_qa3_coverage_pct"],
   "noaa20_darktarget_land_qa3_coverage_pct":no["darktarget_land_qa3_coverage_pct"],
   "cross_platform_deepblue_common_cells_6km":dbcross.get("n"),
   "cross_platform_deepblue_bias_noaa20_minus_snpp":dbcross.get("bias_b_minus_a"),
   "cross_platform_deepblue_pearson_r":dbcross.get("pearson_r"),
   "aeronet_valid_point_collocations":sum(x["valid_point_collocation"] for x in aeronet_rows if x["date"]==date),
   "platform_pair_time_difference_minutes":day["time_difference_minutes"]}
  for k in ["previous_DUEXTTAU_daily_mean","event_DUEXTTAU_daily_mean","next_DUEXTTAU_daily_mean","event_DUEXTTAU_night_1830_2330_mean","event_DUEXTTAU_daytime_0930_1130_mean","event_DUEXTTAU_peak_hour_utc","event_DUEXTTAU_peak_hourly_area_mean"]:
   row[k]=mr.get(k)
  for k in ["previous_DUANGSTR_daily_mean","event_DUANGSTR_daily_mean","next_DUANGSTR_daily_mean","event_DUANGSTR_night_1830_2330_mean","event_DUANGSTR_daytime_0930_1130_mean"]:
   row[k]=ma.get(k)
  context.append(row)
 # Descriptive correlations only (n=8).
 corr={}
 for y in ["event_DUEXTTAU_daily_mean","event_DUEXTTAU_night_1830_2330_mean","event_DUEXTTAU_daytime_0930_1130_mean","event_DUANGSTR_daily_mean","event_DUANGSTR_night_1830_2330_mean","mcd19_8day_dust_best_share_pct"]:
  x=np.array([(r["snpp_deepblue_dust_type0_share_pct"]+r["noaa20_deepblue_dust_type0_share_pct"])/2 for r in context],float)
  yy=np.array([float(r[y]) if r.get(y) is not None and not pd.isna(r.get(y)) else np.nan for r in context],float)
  mask=np.isfinite(x)&np.isfinite(yy)
  corr[y]={"n":int(mask.sum()),"spearman_r":(float(spearmanr(x[mask],yy[mask]).statistic) if mask.sum()>2 and np.isfinite(spearmanr(x[mask],yy[mask]).statistic) else None),
   "p_value_descriptive_only":(float(spearmanr(x[mask],yy[mask]).pvalue) if mask.sum()>2 and np.isfinite(spearmanr(x[mask],yy[mask]).pvalue) else None)}
 OUT.mkdir(parents=False,exist_ok=False)
 def write_csv(name,rows):
  if not rows:return
  with (OUT/name).open("x",encoding="utf-8",newline="") as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 write_csv("viirs_aerosol_platform_metrics_8dates.csv",platform_rows)
 write_csv("deepblue_vs_darktarget_same_platform_8dates.csv",same_rows)
 write_csv("deepblue_cross_platform_near_simultaneous_8dates.csv",cross_db)
 write_csv("darktarget_cross_platform_near_simultaneous_8dates.csv",cross_dt)
 write_csv("aeronet_deepblue_point_collocations_8dates.csv",aeronet_rows)
 write_csv("aerosol_merra2_mcd19_event_context_8dates.csv",context)
 summary={"status":"COMPLETED_8DATE_PAIRED_AEROSOL_ANALYSIS","dates":[x["date"] for x in sel],"platform_granules":len(platform_rows),
  "deepblue_darktarget_same_platform_comparisons":len(same_rows),"cross_platform_deepblue_comparisons":len(cross_db),
  "cross_platform_darktarget_comparisons":len(cross_dt),"aeronet_point_candidates":len(aeronet_rows),
  "aeronet_valid_point_collocations":sum(x["valid_point_collocation"] for x in aeronet_rows),
  "merra2_context_available":MERRA.is_file(),"merra2_duangstr_context_available":MERRA_AE.is_file(),"mcd19_8day_composite_screen_available":MCD.is_file(),
  "descriptive_spearman_correlations_n8":corr,
  "interpretation_limits":["The eight dates are a targeted 2025 April-May sample, not a 29-month time series.","MCD19A2 values are from 8-day composites keyed by composite start date, not daily observations.","Deep Blue AOD550 and Dark Target AOD550 are compared only on same-platform same-slot or near-simultaneous cross-platform cell pairs; no calibration correction is inferred.","Dark Target land QA3 retrieval coverage over bright Syria is limited and is not representative of all Syrian land.","AERONET AOD500 is compared with satellite AOD550 without spectral adjustment; only point/time matches within 10 km and 15 minutes count as collocations.","MERRA-2 is coarse-grid model reanalysis, not ground truth; 72-hour context supports event tracking but not causal attribution.","No nighttime radiance correction factor is estimated or applied."],
  "raw_inputs_modified":False,"production_outputs_modified":False}
 (OUT/"aerosol_8date_analysis_summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False,default=lambda x:x.item() if isinstance(x,np.generic) else x.tolist() if isinstance(x,np.ndarray) else str(x)),encoding="utf-8")
 md=["# VIIRS aerosol and dust cross-check — eight-date Syria sample","",
 "- VIIRS Deep Blue AERDB and Dark Target AERDT C2.1; paired same-platform granules and near-simultaneous SNPP/NOAA-20 overpasses.",
 "- Deep Blue land AOD uses QA2/3; Dark Target land AOD uses QA3 only. Land, coastal and ocean are kept separate.",
 "- Spatial matching uses nearest cell centres and reports both 3 km and 6 km thresholds.",
 "- AERONET point collocations require a valid Deep Blue retrieval within 10 km and 15 minutes of the pixel scan time; AOD500 versus AOD550 remains unadjusted.",
 "- MCD19A2 values are 8-day composite start-date screens; MERRA-2 supplies previous/event/next day hourly dust context.","",
 "## Date-level event context","","| Date | MCD19 8-day dust share | DB dust type0 SNPP | DB dust type0 NOAA20 | DB AOD550 SNPP | DB AOD550 NOAA20 | DT QA3 coverage SNPP | DT QA3 coverage NOAA20 | MERRA2 event DUEXTTAU | MERRA2 night DUEXTTAU | MERRA2 event DUANGSTR |",
 "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
 for x in context:
  def f(v):return "—" if v is None or pd.isna(v) else f"{float(v):.3f}"
  md.append(f"| {x['date']} | {f(x['mcd19_8day_dust_best_share_pct'])} | {f(x['snpp_deepblue_dust_type0_share_pct'])} | {f(x['noaa20_deepblue_dust_type0_share_pct'])} | {f(x['snpp_deepblue_aod550_median'])} | {f(x['noaa20_deepblue_aod550_median'])} | {f(x['snpp_darktarget_land_qa3_coverage_pct'])} | {f(x['noaa20_darktarget_land_qa3_coverage_pct'])} | {f(x['event_DUEXTTAU_daily_mean'])} | {f(x['event_DUEXTTAU_night_1830_2330_mean'])} | {f(x['event_DUANGSTR_daily_mean'])} |")
 md += ["","## Cross-platform and algorithm comparisons","",
 f"- Same-platform Deep Blue versus Dark Target comparisons: {len(same_rows)} rows (two distance thresholds per platform/date).",
 f"- Near-simultaneous cross-platform Deep Blue comparisons: {len(cross_db)} rows (two distance thresholds per date).",
 f"- Near-simultaneous cross-platform Dark Target comparisons: {len(cross_dt)} rows.",
 f"- AERONET valid point/time collocations: {summary['aeronet_valid_point_collocations']} of {len(aeronet_rows)} candidate site-granule pairs.",
 "",
 "## Exploratory associations (n=8)",""]
 for k,v in corr.items():md.append(f"- Mean Deep Blue dust-type share vs {k}: n={v['n']}, Spearman rho={v['spearman_r']}.")
 md += ["","## Interpretation limits","","This eight-date sample can test whether independent aerosol products and reanalysis agree on selected dust episodes and whether the two VIIRS platforms retrieve similar daytime AOD. It cannot by itself attribute the monthly nighttime radiance difference to dust. The sample is deliberately limited to the AERONET/MAIAC date window and must not be presented as complete 29-month coverage.",""]
 (OUT/"README.md").write_text("\n".join(md)+"\n",encoding="utf-8")
 print(json.dumps({"out":str(OUT),"status":summary["status"],"platform_rows":len(platform_rows),"same_product_pairs":len(same_rows),
  "cross_platform_db":len(cross_db),"cross_platform_dt":len(cross_dt),"aeronet_candidates":len(aeronet_rows),
  "aeronet_valid":summary["aeronet_valid_point_collocations"],"context":context,"correlations":corr},ensure_ascii=False))
if __name__=="__main__":main()

