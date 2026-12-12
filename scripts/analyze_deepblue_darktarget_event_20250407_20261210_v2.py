from __future__ import annotations
import csv,json,datetime as dt
from pathlib import Path
import numpy as np,h5py,pandas as pd
from shapely.geometry import shape
from shapely import contains_xy
from scipy.spatial import cKDTree
from scipy.stats import pearsonr,spearmanr

ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
DB_DIR=ROOT/"data/raw/aerosol/viirs_deep_blue_event_test_20250407_20261210"
DT_DIR=ROOT/"data/raw/aerosol/viirs_dark_target_event_test_20250407_20261210"
AERONET=ROOT/"data/raw/aeronet_sda20_all_points_eastern_med_2025_04_05/aeronet_sda20_all_points_2025_04_05.csv"
BOUNDARY=ROOT/"data/raw/new_study_2026/boundaries/geoBoundaries-SYR-ADM0.geojson"
OUT=ROOT/"outputs/new_study_2026/aerosol_deepblue_darktarget_event_20250407_20261210_v2"
if OUT.exists(): raise FileExistsError(OUT)
OUT.mkdir(parents=False,exist_ok=False)
geom=shape(json.loads(BOUNDARY.read_text(encoding="utf-8"))["features"][0]["geometry"])
EARTH=6371.0088
def xyz(lat,lon):
 la=np.deg2rad(lat);lo=np.deg2rad(lon)
 return np.column_stack((np.cos(la)*np.cos(lo),np.cos(la)*np.sin(lo),np.sin(la)))
def distkm(chord): return 2*EARTH*np.arcsin(np.minimum(1,np.asarray(chord)/2))
def stat(a):
 a=np.asarray(a,dtype=float);a=a[np.isfinite(a)]
 if not len(a):return {"n":0,"median":None,"p95":None,"mean":None}
 return {"n":int(len(a)),"median":float(np.median(a)),"p95":float(np.percentile(a,95)),"mean":float(np.mean(a))}
def metric_pair(x,y):
 x=np.asarray(x,float);y=np.asarray(y,float);n=len(x)
 if n==0:return {"n":0}
 e=y-x
 return {"n":n,"db_median":float(np.median(x)),"dt_median":float(np.median(y)),
 "bias_dt_minus_db":float(np.mean(e)),"mae":float(np.mean(np.abs(e))),
 "rmse":float(np.sqrt(np.mean(e**2))),
 "pearson_r":float(pearsonr(x,y).statistic) if n>2 and np.std(x)>0 and np.std(y)>0 else None,
 "spearman_r":float(spearmanr(x,y).statistic) if n>2 else None}
def arr(ds):
 a=np.asarray(ds)
 sf=float(np.asarray(ds.attrs.get("scale_factor",1)).ravel()[0])
 off=float(np.asarray(ds.attrs.get("add_offset",0)).ravel()[0])
 fill=float(np.asarray(ds.attrs.get("_FillValue",-9999)).ravel()[0])
 return a.astype(float)*sf+off,fill
def load_db(p):
 with h5py.File(p,"r") as f:
  lat=np.asarray(f["Latitude"],float);lon=np.asarray(f["Longitude"],float)
  aod,fill=arr(f["Aerosol_Optical_Thickness_550_Land_Best_Estimate"])
  qa=np.asarray(f["Aerosol_Optical_Thickness_QA_Flag_Land"],int)
  typ=np.asarray(f["Aerosol_Type_Land"],int)
  ae,ae_fill=arr(f["Angstrom_Exponent_Land_Best_Estimate"])
  alg=np.asarray(f["Algorithm_Flag_Land"],int)
  scan=np.asarray(f["Scan_Start_Time"],float)
  attrs={k:(v.decode("utf-8","replace") if isinstance(v,bytes) else str(v)) for k,v in f.attrs.items() if k in ["time_coverage_start","time_coverage_end","platform","product_version","l1_version","l1_lut_version"]}
  aod_attrs={k:(np.asarray(v).tolist() if isinstance(v,np.ndarray) else v) for k,v in f["Aerosol_Optical_Thickness_550_Land_Best_Estimate"].attrs.items() if k in ["_FillValue","valid_range","scale_factor","add_offset","long_name"]}
  ae_attrs={k:(np.asarray(v).tolist() if isinstance(v,np.ndarray) else v) for k,v in f["Angstrom_Exponent_Land_Best_Estimate"].attrs.items() if k in ["_FillValue","valid_range","long_name"]}
 inside=contains_xy(geom,lon,lat)&np.isfinite(lat)&np.isfinite(lon)&(lat>=-90)&(lat<=90)
 valid=inside&np.isin(qa,[2,3])&(aod!=fill)&(aod>=0)&(aod<=5)
 return {"path":p,"lat":lat,"lon":lon,"aod":aod,"qa":qa,"type":typ,"ae":ae,"alg":alg,"scan":scan,
         "inside":inside,"valid":valid,"attrs":attrs,"aod_attrs":aod_attrs,"ae_attrs":ae_attrs,"fill":fill,"ae_fill":ae_fill}
def load_dt(p):
 with h5py.File(p,"r") as f:
  lat=np.asarray(f["geolocation_data/latitude"],float);lon=np.asarray(f["geolocation_data/longitude"],float)
  aod,fill=arr(f["geophysical_data/Optical_Depth_Land_And_Ocean"])
  qa=np.asarray(f["geophysical_data/Land_Ocean_Quality_Flag"],int)
  ls=np.asarray(f["geophysical_data/Land_Sea_Flag"],int)
  typ=np.asarray(f["geophysical_data/Aerosol_Type_Land"],int)
  attrs={k:(v.decode("utf-8","replace") if isinstance(v,bytes) else str(v)) for k,v in f.attrs.items() if k in ["time_coverage_start","time_coverage_end","platform","product_version"]}
  aod_attrs={k:(np.asarray(v).tolist() if isinstance(v,np.ndarray) else v) for k,v in f["geophysical_data/Optical_Depth_Land_And_Ocean"].attrs.items() if k in ["_FillValue","valid_range","scale_factor","add_offset","long_name"]}
  qa_attrs={k:(np.asarray(v).tolist() if isinstance(v,np.ndarray) else v) for k,v in f["geophysical_data/Land_Ocean_Quality_Flag"].attrs.items() if k in ["_FillValue","valid_range","long_name"]}
  ls_attrs={k:(np.asarray(v).tolist() if isinstance(v,np.ndarray) else v) for k,v in f["geophysical_data/Land_Sea_Flag"].attrs.items() if k in ["_FillValue","valid_range","long_name"]}
 inside=contains_xy(geom,lon,lat)&np.isfinite(lat)&np.isfinite(lon)&(lat>=-90)&(lat<=90)
 # Product guide: land requires QA=3; ocean allows QA=2/3. Keep coast separate.
 valid_land=inside&(ls==1)&(qa==3)&(aod!=fill)&(aod>=-0.1)&(aod<=5)
 valid_coast=inside&(ls==2)&(qa==3)&(aod!=fill)&(aod>=-0.1)&(aod<=5)
 valid_ocean=inside&(ls==0)&np.isin(qa,[2,3])&(aod!=fill)&(aod>=-0.1)&(aod<=5)
 return {"path":p,"lat":lat,"lon":lon,"aod":aod,"qa":qa,"ls":ls,"type":typ,"inside":inside,
         "valid_land":valid_land,"valid_coast":valid_coast,"valid_ocean":valid_ocean,
         "attrs":attrs,"aod_attrs":aod_attrs,"qa_attrs":qa_attrs,"ls_attrs":ls_attrs,"fill":fill}
db_files={p.name.split(".A")[0].replace("AERDB_L2_VIIRS_",""):p for p in DB_DIR.glob("*.nc")}
dt_files={p.name.split(".A")[0].replace("AERDT_L2_VIIRS_",""):p for p in DT_DIR.glob("*.nc")}
results=[];pair_rows=[];db_loaded={}
for sat in ["SNPP","NOAA20"]:
 if sat not in db_files or sat not in dt_files: raise FileNotFoundError(f"Missing matched {sat} DeepBlue/DarkTarget granule")
 db=load_db(db_files[sat]);dtp=load_dt(dt_files[sat]);db_loaded[sat]=db
 # Spatial nearest-neighbour audit between product cell centres.
 db_ix=np.flatnonzero(db["inside"]);dt_ix=np.flatnonzero(dtp["inside"])
 db_coords=xyz(db["lat"].ravel()[db_ix],db["lon"].ravel()[db_ix])
 dt_coords=xyz(dtp["lat"].ravel()[dt_ix],dtp["lon"].ravel()[dt_ix])
 tree_all=cKDTree(dt_coords);d_all,nn_all=tree_all.query(db_coords,k=1)
 km_all=distkm(d_all)
 # Restrict DT neighbour candidates to interior land, not coast/ocean.
 dt_land_ix=np.flatnonzero(dtp["inside"]&(dtp["ls"]==1))
 land_tree=cKDTree(xyz(dtp["lat"].ravel()[dt_land_ix],dtp["lon"].ravel()[dt_land_ix]))
 db_valid_ix=np.flatnonzero(db["valid"])
 d_land,nn_land=land_tree.query(xyz(db["lat"].ravel()[db_valid_ix],db["lon"].ravel()[db_valid_ix]),k=1)
 km_land=distkm(d_land)
 # QA3 DB subset is a quality-matched sensitivity.
 db_qa3=(db["valid"]&(db["qa"]==3)).ravel()[db_valid_ix]
 paired=[]
 for threshold in [3.0,6.0]:
  keep=km_land<=threshold
  dt_flat=np.flatnonzero(dtp["inside"]&(dtp["ls"]==1))
  # nearest land index maps to flattened DT array index.
  dt_pick=dt_land_ix[nn_land]
  dt_valid=dtp["valid_land"].ravel()[dt_pick]
  common=keep&dt_valid
  common_db=db_valid_ix[common]; common_dt=dt_pick[common]
  dbv=db["aod"].ravel()[common_db];dtv=dtp["aod"].ravel()[common_dt]
  m=metric_pair(dbv,dtv)
  m["distance_km_median"]=float(np.median(km_land[common])) if common.any() else None
  m["distance_km_p95"]=float(np.percentile(km_land[common],95)) if common.any() else None
  m["db_qa3_only_n"]=int((common&db_qa3).sum())
  m["db_qa3_only_metrics"]=metric_pair(db["aod"].ravel()[common_db[db_qa3[common]]],dtp["aod"].ravel()[common_dt[db_qa3[common]]])
  if threshold==3.0: paired=[(common_db,common_dt)]
  if threshold==6.0: pair6=(common_db,common_dt)
  if threshold==3.0: metrics3=m
  else: metrics6=m
 # Build paired CSV at 6km threshold with both cell centers.
 common_db,common_dt=pair6
 for i,j in zip(common_db,common_dt):
  pair_rows.append({"satellite":sat,"date":"2025-04-07","granule_time_utc":db["attrs"]["time_coverage_start"],
   "db_lat":float(db["lat"].ravel()[i]),"db_lon":float(db["lon"].ravel()[i]),"dt_lat":float(dtp["lat"].ravel()[j]),"dt_lon":float(dtp["lon"].ravel()[j]),
   "center_distance_km":float(distkm(np.linalg.norm(xyz(np.array([db["lat"].ravel()[i]]),np.array([db["lon"].ravel()[i]]))[0]-xyz(np.array([dtp["lat"].ravel()[j]]),np.array([dtp["lon"].ravel()[j]]))[0]))),
   "db_aod550":float(db["aod"].ravel()[i]),"db_qa":int(db["qa"].ravel()[i]),"db_aerosol_type":int(db["type"].ravel()[i]),
   "db_angstrom":float(db["ae"].ravel()[i]),"dt_aod550":float(dtp["aod"].ravel()[j]),"dt_qa":int(dtp["qa"].ravel()[j]),
   "dt_land_sea_flag":int(dtp["ls"].ravel()[j]),"dt_aerosol_type":int(dtp["type"].ravel()[j])})
 # Summaries for DB retrievals.
 db_valid=db["valid"];db_ae=db_valid&(db["ae"]!=db["ae_fill"])&(db["ae"]>=-.5)&(db["ae"]<=2.5)
 db_types={str(int(k)):int(v) for k,v in zip(*np.unique(db["type"][db_valid],return_counts=True))}
 db_alg={str(int(k)):int(v) for k,v in zip(*np.unique(db["alg"][db_valid],return_counts=True))}
 # DT retrieval summaries and quality flags.
 dt_types={str(int(k)):int(v) for k,v in zip(*np.unique(dtp["type"][dtp["valid_land"]],return_counts=True))}
 res={"satellite":sat,"deep_blue":{"time":db["attrs"],"syria_geolocated_cells":int(db["inside"].sum()),
  "qa2_or_qa3_valid_cells":int(db_valid.sum()),"qa2_cells":int((db_valid&(db["qa"]==2)).sum()),"qa3_cells":int((db_valid&(db["qa"]==3)).sum()),
  "aod550":stat(db["aod"][db_valid]),"dust_type0_cells":int((db_valid&(db["type"]==0)).sum()),
  "dust_type0_share_pct":float(100*(db_valid&(db["type"]==0)).sum()/db_valid.sum()) if db_valid.any() else None,
  "aerosol_type_counts":db_types,"algorithm_flag_counts":db_alg,"angstrom_valid_n":int(db_ae.sum()),
  "angstrom_median":float(np.median(db["ae"][db_ae])) if db_ae.any() else None,
  "angstrom_p10":float(np.percentile(db["ae"][db_ae],10)) if db_ae.any() else None,
  "angstrom_p90":float(np.percentile(db["ae"][db_ae],90)) if db_ae.any() else None,
  "angstrom_zero_share_pct":float(100*(db_ae&(db["ae"]==0)).sum()/db_ae.sum()) if db_ae.any() else None,
  "aod_sds_attrs":db["aod_attrs"],"angstrom_sds_attrs":db["ae_attrs"]},
  "dark_target":{"time":dtp["attrs"],"syria_geolocated_cells":int(dtp["inside"].sum()),
  "land_cells":int((dtp["inside"]&(dtp["ls"]==1)).sum()),"coastal_cells":int((dtp["inside"]&(dtp["ls"]==2)).sum()),"ocean_cells":int((dtp["inside"]&(dtp["ls"]==0)).sum()),
  "qa3_land_valid_cells":int(dtp["valid_land"].sum()),"qa3_coastal_valid_cells":int(dtp["valid_coast"].sum()),
  "qa2_3_ocean_valid_cells":int(dtp["valid_ocean"].sum()),"land_aod550":stat(dtp["aod"][dtp["valid_land"]]),
  "coastal_aod550":stat(dtp["aod"][dtp["valid_coast"]]),"ocean_aod550":stat(dtp["aod"][dtp["valid_ocean"]]),
  "aerosol_type_counts_land":dt_types,"aod_sds_attrs":dtp["aod_attrs"],"qa_sds_attrs":dtp["qa_attrs"],"landsea_sds_attrs":dtp["ls_attrs"]},
  "spatial_pairing":{"db_to_nearest_dt_any_cell_distance_km_median":float(np.median(km_all)),
  "db_to_nearest_dt_any_cell_distance_km_p95":float(np.percentile(km_all,95)),
  "db_valid_to_nearest_dt_land_distance_km_median":float(np.median(km_land)),
  "db_valid_to_nearest_dt_land_distance_km_p95":float(np.percentile(km_land,95)),
  "db_valid_cells_with_dt_land_neighbor_within_3km":int((km_land<=3).sum()),
  "db_valid_cells_with_dt_land_neighbor_within_6km":int((km_land<=6).sum()),
  "paired_valid_metrics_3km":metrics3,"paired_valid_metrics_6km":metrics6}}
 results.append(res)
# AERONET temporal check for the exact Deep Blue granule times.
df=pd.read_csv(AERONET);df["observation_datetime_utc"]=pd.to_datetime(df["observation_datetime_utc"],utc=True)
d=df[df["date"]=="2025-04-07"].copy()
aeronet_notes=[]
for sat,db in db_loaded.items():
 p=db["path"];granule_start=pd.Timestamp(db["attrs"]["time_coverage_start"]);granule_end=pd.Timestamp(db["attrs"]["time_coverage_end"])
 for site,g in d.groupby("site_name"):
  row=g.iloc[(g["observation_datetime_utc"]-granule_start).abs().argsort()[:1]].iloc[0]
  delta=abs((row["observation_datetime_utc"]-granule_start).total_seconds())/60
  if delta>30: continue
  lat0=float(row["latitude"]);lon0=float(row["longitude"])
  all_idx=np.flatnonzero(np.isfinite(db["lat"])&np.isfinite(db["lon"])&(db["lat"]>-90)&(db["lon"]<90)&(db["lon"]>-180)&(db["lon"]<180))
  tree=cKDTree(xyz(db["lat"].ravel()[all_idx],db["lon"].ravel()[all_idx]))
  chord,nn=tree.query(xyz(np.array([lat0]),np.array([lon0])),k=1)
  cell=all_idx[int(nn[0])];dist=float(distkm(chord[0]))
  ij=np.unravel_index(cell,db["lat"].shape)
  scan_utc=(dt.datetime(1993,1,1,tzinfo=dt.timezone.utc)+dt.timedelta(seconds=float(db["scan"][ij])-37)).isoformat()
  valid=bool(db["valid"][ij])
  aeronet_notes.append({"satellite":sat,"site":site,"aeronet_time_utc":row["observation_datetime_utc"].isoformat(),
   "minutes_from_granule_start":delta,"aeronet_aod500":float(row["total_aod_500nm"]),
   "aeronet_coarse_aod500":float(row["coarse_mode_aod_500nm"]),"nearest_db_cell_distance_km":dist,
   "nearest_db_cell_scan_utc":scan_utc,"nearest_db_cell_aod550":float(db["aod"][ij]),
   "nearest_db_cell_qa":int(db["qa"][ij]),"nearest_db_cell_type":int(db["type"][ij]),
   "nearest_db_cell_valid_qa2_3":valid})
# Outputs
with (OUT/"deepblue_darktarget_paired_syria_cells_20250407.csv").open("x",encoding="utf-8",newline="") as f:
 if pair_rows:
  w=csv.DictWriter(f,fieldnames=list(pair_rows[0]));w.writeheader();w.writerows(pair_rows)
summary={"study":"VIIRS Deep Blue versus Dark Target event comparison over Syria",
 "date":"2025-04-07","product_version":"2.1.0","archive_set":5201,
 "method":"Matched the same UTC start-time granule for each satellite. Deep Blue land AOD uses QA 2/3 (NASA guide); Dark Target land AOD uses QA 3 only, as recommended by NASA. Coastal and ocean classes remain separate. Syria cell centres are selected by the exact ADM0 polygon. Spatial pairs use nearest DT land cell; 3 km and 6 km thresholds are both reported.",
 "files":{"deep_blue":{p.name:{"size_bytes":p.stat().st_size} for p in DB_DIR.glob("*.nc")},"dark_target":{p.name:{"size_bytes":p.stat().st_size} for p in DT_DIR.glob("*.nc")}},
 "platform_results":results,"aeronet_near_overpass":aeronet_notes,
 "limits":["Dark Target land retrieval is intended for vegetated/dark-soiled surfaces and may not retrieve over bright Syrian desert; coverage must be reported, not assumed.","Deep Blue aerosol type is an algorithmic product classification, not ground-truth dust identification.","AERONET AOD is at 500 nm while satellite AOD is at 550 nm; no spectral adjustment was made because the local point table lacks a matched Ångström exponent at those exact observation times.","The AERONET point nearest the NOAA-20 09:48 granule may still have no valid Deep Blue retrieval; a nearby AERONET observation is not automatically a valid satellite collocation.","This one-day pilot cannot establish a multi-year dust effect or explain the full nighttime platform bias. No correction factor is estimated."]}
(OUT/"deepblue_darktarget_event_summary_20250407_20261210.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False,default=lambda x: x.decode("utf-8","replace") if isinstance(x,bytes) else x.item() if isinstance(x,np.generic) else x.tolist() if isinstance(x,np.ndarray) else str(x)),encoding="utf-8")
md=["# VIIRS Deep Blue vs Dark Target — Syria event pilot, 7 April 2025","",
"## Processing choices","",
"- Same six-minute UTC granule time matched between Deep Blue and Dark Target for each satellite.",
"- Deep Blue land AOD: QA 2 or 3. Dark Target land AOD: QA 3 only, following the NASA product guide.",
"- Land (flag 1), coastal (flag 2), and ocean (flag 0) remain separate.",
"- AOD values are scaled using each SDS's own scale_factor and add_offset.",
"- Spatial comparison uses nearest Dark Target land cell; both 3 km and 6 km distance thresholds are reported.",
"",
"## Platform results",""]
for x in results:
 db=x["deep_blue"];td=x["dark_target"];sp=x["spatial_pairing"]
 md += [f"### {x['satellite']}",
 f"- Granule: Deep Blue {db['time'].get('time_coverage_start')}–{db['time'].get('time_coverage_end')}; Dark Target {td['time'].get('time_coverage_start')}–{td['time'].get('time_coverage_end')}.",
 f"- Deep Blue Syria cells: {db['syria_geolocated_cells']:,}; QA2/3 valid: {db['qa2_or_qa3_valid_cells']:,}; QA3: {db['qa3_cells']:,}; AOD550 median/p95: {db['aod550']['median']:.3f}/{db['aod550']['p95']:.3f}.",
 f"- Deep Blue dust-type (code 0) among QA2/3 valid: {db['dust_type0_cells']:,} ({db['dust_type0_share_pct']:.1f}%).",
 f"- Dark Target Syria cells: {td['syria_geolocated_cells']:,}; interior land QA3 valid: {td['qa3_land_valid_cells']:,}; coastal QA3 valid: {td['qa3_coastal_valid_cells']:,}; ocean QA2/3 valid: {td['qa2_3_ocean_valid_cells']:,}.",
 f"- Dark Target land AOD550 median/p95: {td['land_aod550']['median']}/{td['land_aod550']['p95']}.",
 f"- Nearest-cell distance DB→DT: median {sp['db_to_nearest_dt_any_cell_distance_km_median']:.3f} km, p95 {sp['db_to_nearest_dt_any_cell_distance_km_p95']:.3f} km.",
 f"- Paired QA-valid land cells within 3 km: {sp['paired_valid_metrics_3km']['n']}; within 6 km: {sp['paired_valid_metrics_6km']['n']}; 6-km pair metrics: {sp['paired_valid_metrics_6km']}.",""]
md += ["## AERONET timing check",""]
for a in aeronet_notes:
 md.append(f"- {a['satellite']} / {a['site']}: AERONET {a['aeronet_time_utc']} (AOD500={a['aeronet_aod500']:.3f}, coarse AOD500={a['aeronet_coarse_aod500']:.3f}); nearest Deep Blue cell {a['nearest_db_cell_distance_km']:.2f} km away, scan {a['nearest_db_cell_scan_utc']}, QA={a['nearest_db_cell_qa']}, valid={a['nearest_db_cell_valid_qa2_3']}.")
md += ["","## Interpretation and limits","",
"Deep Blue and Dark Target are compared only on the same platform and same six-minute acquisition slot. Dark Target land coverage is not expected to match Deep Blue over bright desert because its land retrieval is designed for vegetated/dark-soiled surfaces. Dust type is an algorithmic classification, not an independent observation. AERONET is used only as a timing/point-context check; its 500 nm AOD is not spectrally adjusted to 550 nm here.",
"",
"This is a single-day pilot. It does not establish a causal dust contribution to the nighttime inter-platform residual and does not justify a correction factor. Raw downloaded files were not altered."]
(OUT/"deepblue_darktarget_event_summary_20250407_20261210.md").write_text("\n".join(md)+"\n",encoding="utf-8")
print(json.dumps({"out":str(OUT),"results":results,"aeronet":aeronet_notes,"paired_csv_rows":len(pair_rows)},ensure_ascii=False))

