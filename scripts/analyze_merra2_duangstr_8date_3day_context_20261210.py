from __future__ import annotations
import csv,datetime as dt,json,io
from pathlib import Path
import geopandas as gpd,h5py,numpy as np,requests
from shapely.geometry import Point
ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
ENV=ROOT/".env";BOUNDARY=ROOT/"data/processed/boundaries/syria_adm.gpkg"
PAIRSEL=ROOT/"outputs/new_study_2026/aerosol_8date_granule_selection_matched_20261210/matched_pairs.json"
OUT=ROOT/"outputs/new_study_2026/merra2_8date_duangstr_3day_context_20261210"
CID="C1276812830-GES_DISC";VAR="DUANGSTR"
if OUT.exists():raise FileExistsError(OUT)
token=""
for line in ENV.read_text(encoding="utf-8-sig").splitlines():
 s=line.strip()
 if s and not s.startswith("#") and "=" in s:
  k,v=s.split("=",1)
  if k.strip()=="EARTHDATA_TOKEN":token=v.strip().strip('"').strip("'")
if not token:raise RuntimeError("EARTHDATA_TOKEN missing")
events=[dt.date.fromisoformat(x["date"]) for x in json.loads(PAIRSEL.read_text(encoding="utf-8"))["dates"]]
needed=sorted({d+dt.timedelta(days=o) for d in events for o in (-1,0,1)})
gdf=gpd.read_file(BOUNDARY,layer="adm0_national")
if gdf.crs is None or gdf.crs.to_epsg()!=4326:gdf=gdf.to_crs("EPSG:4326")
geom=gdf.geometry.union_all()
lats=-90+np.arange(244,257,dtype=float)*.5;lons=-180+np.arange(344,357,dtype=float)*.625
inside=np.array([[geom.covers(Point(float(lon),float(lat))) for lon in lons] for lat in lats],bool)
weights=np.cos(np.deg2rad(lats))[:,None]*np.ones((1,len(lons)));sw=weights[inside]
sess=requests.Session();sess.headers.update({"Authorization":f"Bearer {token}"})
hourly=[];daily=[];granules={}
for day in needed:
 ds=day.isoformat()
 r=sess.get("https://cmr.earthdata.nasa.gov/search/granules.umm_json",
  params={"collection_concept_id":CID,"temporal":f"{ds}T00:00:00Z,{(day+dt.timedelta(days=1)).isoformat()}T00:00:00Z","page_size":100},timeout=60)
 r.raise_for_status()
 matches=[x for x in r.json().get("items",[]) if x.get("umm",{}).get("GranuleUR","").endswith(f"MERRA2_400.tavg1_2d_aer_Nx.{day:%Y%m%d}.nc4")]
 if len(matches)!=1:raise RuntimeError(f"Expected one MERRA2 granule for {ds}, found {len(matches)}")
 links=matches[0]["umm"].get("RelatedUrls",[])
 urls=[x["URL"] for x in links if "OPENDAP" in (x.get("Type","")+" "+x.get("Subtype","")+" "+x.get("Description","")).upper()]
 if len(urls)!=1:raise RuntimeError(f"Expected one OPeNDAP link for {ds}")
 url=urls[0] if urls[0].endswith(".dap.nc4") else urls[0]+".dap.nc4"
 granules[ds]=matches[0]["umm"]["GranuleUR"]
 q=sess.get(url,params={"dap4.ce":"/DUANGSTR[0:1:23][244:1:256][344:1:356]"},timeout=120);q.raise_for_status()
 with h5py.File(io.BytesIO(q.content),"r") as f:
  a=np.asarray(f[VAR],float)
  if a.shape!=(24,13,13):raise RuntimeError(f"Unexpected DUANGSTR shape {a.shape} for {ds}")
  attrs={k:(v.decode("utf-8","replace") if isinstance(v,bytes) else np.asarray(v).tolist() if isinstance(v,np.ndarray) else v) for k,v in f[VAR].attrs.items() if k in ["long_name","units","scale_factor","add_offset","_FillValue"]}
 for ti in range(24):
  timestamp=dt.datetime.combine(day,dt.time(0,30),tzinfo=dt.timezone.utc)+dt.timedelta(hours=ti)
  v=a[ti][inside];valid=np.isfinite(v)&(np.abs(v)<1e14);sel=v[valid];ww=sw[valid]
  if not len(sel):raise RuntimeError(f"No valid DUANGSTR Syria cells for {ds} {timestamp}")
  hourly.append({"date":ds,"time_index":ti,"time_utc":timestamp.isoformat().replace("+00:00","Z"),
   "DUANGSTR_area_weighted_mean":float(np.average(sel,weights=ww)),"DUANGSTR_median":float(np.median(sel)),
   "DUANGSTR_p95":float(np.percentile(sel,95)),"DUANGSTR_max":float(np.max(sel)),"valid_syria_cells":int(len(sel))})
for day in needed:
 ds=day.isoformat();h=[x for x in hourly if x["date"]==ds]
 def mean(sel):return float(np.mean([x["DUANGSTR_area_weighted_mean"] for x in h if sel(x)]))
 peak=max(h,key=lambda x:x["DUANGSTR_area_weighted_mean"])
 daily.append({"date":ds,"DUANGSTR_daily_mean":mean(lambda x:True),
  "DUANGSTR_daytime_0930_1130_mean":mean(lambda x:dt.datetime.fromisoformat(x["time_utc"].replace("Z","+00:00")).hour in [9,10,11]),
  "DUANGSTR_night_1830_2330_mean":mean(lambda x:dt.datetime.fromisoformat(x["time_utc"].replace("Z","+00:00")).hour in [18,19,20,21,22,23]),
  "DUANGSTR_peak_hour_utc":peak["time_utc"],"DUANGSTR_peak_hourly_area_mean":peak["DUANGSTR_area_weighted_mean"]})
events_rows=[]
for day in events:
 row={"event_date":day.isoformat()}
 for label,dd in [("previous",day-dt.timedelta(days=1)),("event",day),("next",day+dt.timedelta(days=1))]:
  q=next(x for x in daily if x["date"]==dd.isoformat())
  for k,v in q.items():
   if k!="date":row[f"{label}_{k}"]=v
 events_rows.append(row)
OUT.mkdir(parents=False,exist_ok=False)
def write(name,rows):
 with (OUT/name).open("x",encoding="utf-8",newline="") as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write("merra2_duangstr_hourly_3day_windows_8events.csv",hourly)
write("merra2_duangstr_daily_3day_context_8events.csv",daily)
write("merra2_duangstr_event_previous_next_comparison_8events.csv",events_rows)
summary={"status":"PASS_AUTHENTICATED_DAP4_24_DAILY_DUANGSTR_SUBSETS","collection":"M2T1NXAER.5.12.4","variable":VAR,
 "variable_attributes":attrs,"event_dates":[x.isoformat() for x in events],"daily_granules":len(needed),
 "syria_cell_centres":int(inside.sum()),"granules":granules,
 "time_convention":"Hourly means centred at 00:30 through 23:30 UTC; coordinates derived from global grid indices.",
 "spatial_method":"0.5-degree x 0.625-degree grid; 59 Syria ADM0 cell centres; cos(latitude) area weights.",
 "interpretation_limit":"DUANGSTR is the modelled dust Ångström parameter (470-870 nm), not a direct AERONET measurement or satellite retrieval.",
 "raw_full_granules_downloaded":False,"production_outputs_modified":False}
(OUT/"merra2_duangstr_8date_context_summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False,default=lambda x:x.item() if isinstance(x,np.generic) else x.tolist() if isinstance(x,np.ndarray) else str(x)),encoding="utf-8")
md=["# MERRA-2 dust Ångström parameter — eight-date 72-hour context","","Variable: DUANGSTR, dust Ångström parameter (470–870 nm), M2T1NXAER.5.12.4.","Hourly means are labelled at 00:30–23:30 UTC. Each event date includes the preceding and following day; 59 Syria ADM0 cell centres are area-weighted by cos(latitude).","","| Event date | Previous day mean | Event day mean | Next day mean | Event night mean | Event daytime mean |","|---|---:|---:|---:|---:|---:|"]
for x in events_rows:
 md.append(f"| {x['event_date']} | {x['previous_DUANGSTR_daily_mean']:.3f} | {x['event_DUANGSTR_daily_mean']:.3f} | {x['next_DUANGSTR_daily_mean']:.3f} | {x['event_DUANGSTR_night_1830_2330_mean']:.3f} | {x['event_DUANGSTR_daytime_0930_1130_mean']:.3f} |")
md += ["","MERRA-2 is model reanalysis. DUANGSTR is a modelled dust-size indicator; do not treat it as an observed Ångström exponent or as ground truth."]
(OUT/"README.md").write_text("\n".join(md)+"\n",encoding="utf-8")
print(json.dumps({"out":str(OUT),"status":summary["status"],"event_rows":events_rows},ensure_ascii=False))

