from __future__ import annotations
import csv,datetime as dt,hashlib,json,math
from pathlib import Path
import geopandas as gpd
import h5py,numpy as np,requests
from shapely.geometry import Point

ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
ENV=ROOT/".env"
BOUNDARY=ROOT/"data/processed/boundaries/syria_adm.gpkg"
PAIRSEL=ROOT/"outputs/new_study_2026/aerosol_8date_granule_selection_matched_20261210/matched_pairs.json"
OUT=ROOT/"outputs/new_study_2026/merra2_8date_3day_context_20261210"
COLLECTION_ID="C1276812830-GES_DISC"
COLLECTION="M2T1NXAER.5.12.4"
VARIABLES=("DUEXTTAU","DUCMASS","DUSMASS")
INDEX={"time":"0:1:23","latitude":"244:1:256","longitude":"344:1:356"}
VAR_INFO={"DUEXTTAU":{"long_name":"Dust Extinction AOT [550 nm]","units":"1"},
 "DUCMASS":{"long_name":"Dust Column Mass Density","units":"kg m-2"},
 "DUSMASS":{"long_name":"Dust Surface Mass Concentration","units":"kg m-3"}}
def load_token():
 for line in ENV.read_text(encoding="utf-8-sig").splitlines():
  s=line.strip()
  if s and not s.startswith("#") and "=" in s:
   k,v=s.split("=",1)
   if k.strip()=="EARTHDATA_TOKEN" and v.strip().strip('"').strip("'"):return v.strip().strip('"').strip("'")
 raise RuntimeError("EARTHDATA_TOKEN missing")
def get_opendap(session, granule):
 r=session.get("https://cmr.earthdata.nasa.gov/search/granules.umm_json",
  params={"collection_concept_id":COLLECTION_ID,"temporal":f"{granule}T00:00:00Z,{(dt.date.fromisoformat(granule)+dt.timedelta(days=1)).isoformat()}T00:00:00Z","page_size":100},timeout=60)
 r.raise_for_status()
 matches=[x for x in r.json().get("items",[]) if x.get("umm",{}).get("GranuleUR","").endswith(f"MERRA2_400.tavg1_2d_aer_Nx.{granule.replace('-','')}.nc4")]
 if len(matches)!=1:raise RuntimeError(f"Expected one MERRA2 granule for {granule}, got {len(matches)}")
 links=matches[0]["umm"].get("RelatedUrls",[])
 urls=[x["URL"] for x in links if "OPENDAP" in (x.get("Type","")+" "+x.get("Subtype","")+" "+x.get("Description","")).upper()]
 if len(urls)!=1:raise RuntimeError(f"Expected one OPeNDAP link for {granule}, got {len(urls)}")
 u=urls[0]
 return matches[0]["umm"]["GranuleUR"],(u if u.endswith(".dap.nc4") else u+".dap.nc4")
def fetch(session,url,var):
 expr=f"/{var}[0:1:23][244:1:256][344:1:356]"
 r=session.get(url,params={"dap4.ce":expr},timeout=120);r.raise_for_status()
 import io
 with h5py.File(io.BytesIO(r.content),"r") as f:
  a=np.asarray(f[var],dtype=np.float64)
  if a.shape!=(24,13,13):raise RuntimeError(f"Bad shape {var}: {a.shape}")
  attrs={}
  for k,v in f[var].attrs.items():
   if k in ["long_name","units","scale_factor","add_offset","_FillValue"]:
    attrs[k]=v.decode("utf-8","replace") if isinstance(v,bytes) else np.asarray(v).tolist() if isinstance(v,np.ndarray) else v
 return a,attrs,len(r.content)
def main():
 if OUT.exists():raise FileExistsError(OUT)
 dates=json.loads(PAIRSEL.read_text(encoding="utf-8"))["dates"]
 event_dates=[dt.date.fromisoformat(x["date"]) for x in dates]
 needed=sorted({d+dt.timedelta(days=o) for d in event_dates for o in (-1,0,1)})
 boundary=gpd.read_file(BOUNDARY,layer="adm0_national")
 if boundary.crs is None or boundary.crs.to_epsg()!=4326:boundary=boundary.to_crs("EPSG:4326")
 geom=boundary.geometry.union_all()
 latitudes=-90.0+np.arange(244,257,dtype=float)*0.5
 longitudes=-180.0+np.arange(344,357,dtype=float)*0.625
 if not np.allclose(latitudes,np.arange(32.0,38.01,0.5)):raise RuntimeError("Unexpected MERRA latitude grid")
 if not np.allclose(longitudes,np.arange(35.0,42.501,0.625)):raise RuntimeError("Unexpected MERRA longitude grid")
 inside=np.array([[geom.covers(Point(float(lon),float(lat))) for lon in longitudes] for lat in latitudes],dtype=bool)
 if int(inside.sum())<10:raise RuntimeError(f"Too few Syria grid cells: {inside.sum()}")
 weights=np.cos(np.deg2rad(latitudes))[:,None]*np.ones((1,len(longitudes)))
 sw=weights[inside]
 session=requests.Session();session.headers.update({"Authorization":f"Bearer {load_token()}"})
 daily_arrays={};granule_meta={};var_attrs={};response_bytes={}
 hourly_rows=[];grid_rows=[]
 for day in needed:
  ds=day.isoformat();granule,url=get_opendap(session,ds);granule_meta[ds]={"granule":granule,"dap4_url_host":__import__("urllib.parse").parse.urlparse(url).hostname}
  arrays={}
  for var in VARIABLES:
   arr,attrs,nbytes=fetch(session,url,var);arrays[var]=arr;var_attrs[var]=attrs;response_bytes[f"{ds}:{var}"]=nbytes
  daily_arrays[ds]=arrays
  for ti in range(24):
   timestamp=dt.datetime.combine(day,dt.time(0,30),tzinfo=dt.timezone.utc)+dt.timedelta(hours=ti)
   row={"date":ds,"time_index":ti,"time_utc":timestamp.isoformat().replace("+00:00","Z"),"syria_cell_centres":int(inside.sum())}
   for var in VARIABLES:
    values=arrays[var][ti][inside];valid=np.isfinite(values)&(np.abs(values)<1e14)
    v=values[valid];ww=sw[valid]
    if not len(v):raise RuntimeError(f"No valid Syria values for {ds} {timestamp} {var}")
    row[f"{var}_area_weighted_mean"]=float(np.average(v,weights=ww))
    row[f"{var}_median"]=float(np.median(v));row[f"{var}_p95"]=float(np.percentile(v,95))
    row[f"{var}_max"]=float(np.max(v));row[f"{var}_valid_cells"]=int(len(v))
   hourly_rows.append(row)
   for i,lat in enumerate(latitudes):
    for j,lon in enumerate(longitudes):
     if inside[i,j]:
      grid_rows.append({"date":ds,"time_utc":row["time_utc"],"latitude":float(lat),"longitude":float(lon),
       "DUEXTTAU":float(arrays["DUEXTTAU"][ti,i,j]),"DUCMASS":float(arrays["DUCMASS"][ti,i,j]),
       "DUSMASS":float(arrays["DUSMASS"][ti,i,j])})
 # Per-date context summaries and event-level three-day comparisons.
 daily_rows=[]
 for day in needed:
  ds=day.isoformat();h=[x for x in hourly_rows if x["date"]==ds]
  def mean(var,sel):return float(np.mean([x[f"{var}_area_weighted_mean"] for x in h if sel(x)]))
  daily={"date":ds,"event_day_role":"event" if day in event_dates else "previous_or_next"}
  for var in VARIABLES:
   daily[f"{var}_daily_mean"]=mean(var,lambda x:True)
   daily[f"{var}_daytime_0930_1130_mean"]=mean(var,lambda x:dt.datetime.fromisoformat(x["time_utc"].replace("Z","+00:00")).hour in [9,10,11])
   daily[f"{var}_night_1830_2330_mean"]=mean(var,lambda x:dt.datetime.fromisoformat(x["time_utc"].replace("Z","+00:00")).hour in [18,19,20,21,22,23])
   peak=max(h,key=lambda x:x[f"{var}_area_weighted_mean"])
   daily[f"{var}_peak_hour_utc"]=peak["time_utc"];daily[f"{var}_peak_hourly_area_mean"]=peak[f"{var}_area_weighted_mean"]
  daily_rows.append(daily)
 event_rows=[]
 for day in event_dates:
  prev=(day-dt.timedelta(days=1)).isoformat();cur=day.isoformat();nxt=(day+dt.timedelta(days=1)).isoformat()
  row={"event_date":cur}
  for var in VARIABLES:
   for label,ds in [("previous",prev),("event",cur),("next",nxt)]:
    q=next(x for x in daily_rows if x["date"]==ds)
    for metric in ["daily_mean","daytime_0930_1130_mean","night_1830_2330_mean","peak_hour_utc","peak_hourly_area_mean"]:
     row[f"{label}_{var}_{metric}"]=q[f"{var}_{metric}"]
   row[f"{var}_event_minus_previous_daily_mean"]=row[f"event_{var}_daily_mean"]-row[f"previous_{var}_daily_mean"]
   row[f"{var}_event_minus_next_daily_mean"]=row[f"event_{var}_daily_mean"]-row[f"next_{var}_daily_mean"]
  pair=next(x for x in dates if x["date"]==cur)
  row["SNPP_DeepBlue_granule_start_hhmm"]=pair["SNPP"]["hhmm"];row["NOAA20_DeepBlue_granule_start_hhmm"]=pair["NOAA20"]["hhmm"]
  event_rows.append(row)
 OUT.mkdir(parents=False,exist_ok=False)
 def write_csv(name,rows):
  with (OUT/name).open("x",encoding="utf-8",newline="") as f:
   w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 write_csv("merra2_syria_hourly_3day_windows_8events.csv",hourly_rows)
 write_csv("merra2_syria_gridcell_hourly_3day_windows_8events.csv",grid_rows)
 write_csv("merra2_syria_daily_3day_context_8events.csv",daily_rows)
 write_csv("merra2_syria_event_previous_next_comparison_8events.csv",event_rows)
 summary={"status":"PASS_AUTHENTICATED_DAP4_24_DAILY_SUBSETS","collection":COLLECTION,"collection_concept_id":COLLECTION_ID,
  "event_dates":[x.isoformat() for x in event_dates],"daily_granules":len(needed),"hourly_rows":len(hourly_rows),"syria_grid_cell_centres":int(inside.sum()),
  "variables":VAR_INFO,"variable_attributes":var_attrs,"dap4_response_bytes":response_bytes,"granules":granule_meta,
  "time_convention":"MERRA-2 hourly means centred at 00:30 through 23:30 UTC; the DAP4 time dimension scale is constant zero, so timestamps are derived from the documented hourly-mean convention.",
  "spatial_method":"0.5-degree latitude x 0.625-degree longitude; grid indices 244:256 and 344:356; only cell centres covered by Syria ADM0; area weighting by cos(latitude).",
  "event_windows":"For each event date, retrieve the full previous, event, and next UTC days (72 hourly time steps) to track dust evolution. Daytime 09:30-11:30 UTC is reported alongside the broad nighttime 18:30-23:30 UTC window.",
  "interpretation_limit":"MERRA-2 is model reanalysis, not direct observation or ground truth; 0.5x0.625 degree cells cannot resolve local dust plumes or replace AERONET/VIIRS retrievals.",
  "raw_full_granules_downloaded":False,"production_outputs_modified":False,"raw_project_data_modified":False}
 (OUT/"merra2_8date_3day_context_summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False,default=lambda x:x.decode("utf-8","replace") if isinstance(x,bytes) else x.item() if isinstance(x,np.generic) else x.tolist() if isinstance(x,np.ndarray) else str(x)),encoding="utf-8")
 md=["# MERRA-2 72-hour dust context for the eight AERONET/VIIRS dates","","- Collection: M2T1NXAER.5.12.4 (GES DISC OPeNDAP DAP4).","- Variables: DUEXTTAU (550 nm dust AOT), DUCMASS, DUSMASS.","- For each event date, retrieved the full previous day, event day, and following day (72 hourly means).",
 "- Syria statistics use only ADM0 cell centres in the 13x13 subset; area weights are cos(latitude).","- Hourly timestamps are MERRA-2 hourly-mean centres (00:30–23:30 UTC).","","## Event-date comparison","","| Event date | Prev DUEXTTAU daily mean | Event daily mean | Next daily mean | Event night mean (18:30–23:30) | Event daytime mean (09:30–11:30) |",
 "|---|---:|---:|---:|---:|---:|"]
 for x in event_rows:
  md.append(f"| {x['event_date']} | {x['previous_DUEXTTAU_daily_mean']:.4f} | {x['event_DUEXTTAU_daily_mean']:.4f} | {x['next_DUEXTTAU_daily_mean']:.4f} | {x['event_DUEXTTAU_night_1830_2330_mean']:.4f} | {x['event_DUEXTTAU_daytime_0930_1130_mean']:.4f} |")
 md += ["","## Limitations","","MERRA-2 is a coarse-grid model reanalysis, not ground truth. A daily or hourly dust-AOT signal can support regional event context, but cannot prove that dust caused a nighttime radiance residual. Compare its time series with the VIIRS daytime retrievals and AERONET only after accounting for their different observation times and spatial footprints."]
 (OUT/"README.md").write_text("\n".join(md)+"\n",encoding="utf-8")
 print(json.dumps({"out":str(OUT),"status":summary["status"],"daily_granules":len(needed),"syria_cell_centres":int(inside.sum()),"event_summary":[{k:x[k] for k in ["event_date","previous_DUEXTTAU_daily_mean","event_DUEXTTAU_daily_mean","next_DUEXTTAU_daily_mean","event_DUEXTTAU_night_1830_2330_mean","event_DUEXTTAU_daytime_0930_1130_mean"]} for x in event_rows]},ensure_ascii=False))
if __name__=="__main__":main()

