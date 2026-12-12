from __future__ import annotations
import csv,datetime as dt,hashlib,io,json,re
from pathlib import Path
import geopandas as gpd,h5py,numpy as np,pandas as pd,requests
from shapely.geometry import Point
from scipy.stats import pearsonr,spearmanr
ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
ENV=ROOT/".env"
BOUNDARY=ROOT/"data/processed/boundaries/syria_adm.gpkg"
RESID=ROOT/"data/readiness/project_closure_2026_11/noaa20_bias_dust_snow_monthly_screen_2026_12_06/monthly_residual_screen.csv"
OUT=ROOT/"outputs/new_study_2026/merra2_monthly_dust_29months_20261210"
CID="C1276812866-GES_DISC"
COLLECTION="M2TMNXAER.5.12.4"
VARS=["DUEXTTAU","DUANGSTR","DUCMASS","DUSMASS","DUEXTT25","DUCMASS25"]
VAR_INFO={"DUEXTTAU":"Dust extinction AOT at 550 nm","DUANGSTR":"Dust Angstrom parameter at 470-870 nm",
 "DUCMASS":"Dust column mass density","DUSMASS":"Dust surface mass concentration",
 "DUEXTT25":"Dust extinction AOT at 550 nm for PM2.5","DUCMASS25":"Dust column mass density for PM2.5"}
def load_token():
 for line in ENV.read_text(encoding="utf-8-sig").splitlines():
  s=line.strip()
  if s and not s.startswith("#") and "=" in s:
   k,v=s.split("=",1)
   if k.strip()=="EARTHDATA_TOKEN":return v.strip().strip('"').strip("'")
 raise RuntimeError("EARTHDATA_TOKEN missing")
def safe(v):
 if isinstance(v,bytes):return v.decode("utf-8","replace")
 if isinstance(v,np.generic):return v.item()
 if isinstance(v,np.ndarray):return v.tolist()
 return str(v) if not isinstance(v,(str,int,float,bool,type(None))) else v
def corr(x,y):
 x=np.asarray(x,float);y=np.asarray(y,float);m=np.isfinite(x)&np.isfinite(y);x=x[m];y=y[m]
 if len(x)<3:return {"n":int(len(x)),"spearman_rho":None,"spearman_p":None,"pearson_r":None,"pearson_p":None}
 sp=spearmanr(x,y);pr=pearsonr(x,y)
 return {"n":int(len(x)),"spearman_rho":float(sp.statistic) if np.isfinite(sp.statistic) else None,
  "spearman_p":float(sp.pvalue) if np.isfinite(sp.pvalue) else None,
  "pearson_r":float(pr.statistic) if np.isfinite(pr.statistic) else None,
  "pearson_p":float(pr.pvalue) if np.isfinite(pr.pvalue) else None}
def main():
 if OUT.exists():raise FileExistsError(OUT)
 resid=pd.read_csv(RESID);months=resid["month"].astype(str).tolist()
 if len(months)!=29 or months[0]!="2023-01" or months[-1]!="2025-05":raise RuntimeError(f"Unexpected monthly residual period: {len(months)} {months[:1]} {months[-1:]}")
 gdf=gpd.read_file(BOUNDARY,layer="adm0_national")
 if gdf.crs is None or gdf.crs.to_epsg()!=4326:gdf=gdf.to_crs("EPSG:4326")
 geom=gdf.geometry.union_all()
 lats=-90+np.arange(244,257,dtype=float)*.5;lons=-180+np.arange(344,357,dtype=float)*.625
 inside=np.array([[geom.covers(Point(float(lon),float(lat))) for lon in lons] for lat in lats],bool)
 if int(inside.sum())<10:raise RuntimeError(f"Too few Syria grid centres: {inside.sum()}")
 weights=np.cos(np.deg2rad(lats))[:,None]*np.ones((1,len(lons)));sw=weights[inside]
 session=requests.Session();session.headers.update({"Authorization":f"Bearer {load_token()}"})
 start=months[0]+"-01";end="2025-06-01"
 cmr=session.get("https://cmr.earthdata.nasa.gov/search/granules.umm_json",
  params={"collection_concept_id":CID,"temporal":f"{start}T00:00:00Z,{end}T00:00:00Z","page_size":100},timeout=60)
 cmr.raise_for_status();items=cmr.json().get("items",[])
 granule_by_month={}
 for it in items:
  u=it.get("umm",{});ur=u.get("GranuleUR","")
  m=re.search(r"MERRA2_400\.tavgM_2d_aer_Nx\.(\d{6})\.nc4$",ur)
  if m:granule_by_month[m.group(1)]=u
 missing=[m.replace("-","") for m in months if m.replace("-","") not in granule_by_month]
 if missing:raise RuntimeError(f"Missing MERRA2 monthly granules: {missing}")
 OUT.mkdir(parents=False,exist_ok=False)
 rows=[];grid_rows=[];granule_meta={};var_attrs={};response_bytes={}
 for month in months:
  ym=month.replace("-","");u=granule_by_month[ym]
  links=u.get("RelatedUrls",[])
  urls=[x["URL"] for x in links if "OPENDAP" in (x.get("Type","")+" "+x.get("Subtype","")+" "+x.get("Description","")).upper()]
  if len(urls)!=1:raise RuntimeError(f"Expected one OPeNDAP URL for {month}, got {len(urls)}")
  url=urls[0] if urls[0].endswith(".dap.nc4") else urls[0]+".dap.nc4"
  granule_meta[month]={"granule_ur":u.get("GranuleUR"),"temporal":u.get("TemporalExtent",{}).get("RangeDateTime",{}),
   "opendap_host":__import__("urllib.parse").parse.urlparse(url).hostname}
  arrays={}
  for var in VARS:
   resp=session.get(url,params={"dap4.ce":f"/{var}[0:1:0][244:1:256][344:1:356]"},timeout=120)
   if resp.status_code!=200:raise RuntimeError(f"DAP4 {month} {var}: HTTP{resp.status_code} {resp.text[:300]}")
   response_bytes[f"{month}:{var}"]=len(resp.content)
   with h5py.File(io.BytesIO(resp.content),"r") as f:
    a=np.asarray(f[var][0],dtype=np.float64)
    if a.shape!=(13,13):raise RuntimeError(f"Bad shape {month} {var}: {a.shape}")
    arrays[var]=a
    if var not in var_attrs:
     var_attrs[var]={k:safe(v) for k,v in f[var].attrs.items() if k in ["long_name","units","_FillValue","scale_factor","add_offset"]}
  row={"month":month,"syria_grid_cell_centres":int(inside.sum())}
  for var,a in arrays.items():
   v=a[inside];valid=np.isfinite(v)&(np.abs(v)<1e14);q=v[valid];ww=sw[valid]
   if not len(q):raise RuntimeError(f"No valid Syria values for {month} {var}")
   row[f"{var}_area_weighted_mean"]=float(np.average(q,weights=ww))
   row[f"{var}_median"]=float(np.median(q));row[f"{var}_p95"]=float(np.percentile(q,95))
   row[f"{var}_max"]=float(np.max(q));row[f"{var}_valid_cells"]=int(len(q))
  if "DUEXTTAU" in arrays and "DUEXTT25" in arrays:
   den=row["DUEXTTAU_area_weighted_mean"];row["dust_pm25_aot_share_pct"]=float(100*row["DUEXTT25_area_weighted_mean"]/den) if den>0 else None
  rows.append(row)
  for i,lat in enumerate(lats):
   for j,lon in enumerate(lons):
    if inside[i,j]:
     rec={"month":month,"latitude":float(lat),"longitude":float(lon)}
     for var,a in arrays.items():rec[var]=float(a[i,j])
     grid_rows.append(rec)
 # Merge with the existing 29-month radiance residual and covariate screen.
 merged=resid.merge(pd.DataFrame(rows),on="month",how="inner",validate="one_to_one")
 if len(merged)!=29:raise RuntimeError(f"Monthly merge incomplete: {len(merged)}/29")
 metrics={}
 residual_vars=["all_valid_bias_noaa20_minus_snpp","strict_interior_qa0_same_lwm_bias_noaa20_minus_snpp"]
 aerosol_vars=[f"{v}_area_weighted_mean" for v in VARS]+["dust_pm25_aot_share_pct"]
 for rv in residual_vars:
  metrics[rv]={}
  for av in aerosol_vars:
   metrics[rv][av]={"monthly_levels":corr(merged[rv],merged[av]),
    "first_differences":corr(merged[rv].diff(),merged[av].diff())}
  metrics[rv]["MCD19A2_algorithmic_dust_model_share"]={"monthly_levels":corr(merged[rv],merged["mcd19a2_dust_model_share_of_strict_pct"]),
    "first_differences":corr(merged[rv].diff(),merged["mcd19a2_dust_model_share_of_strict_pct"].diff())}
  metrics[rv]["MERRA2_DUEXTTAU_vs_MCD19_dust_share"]={"monthly_levels":corr(merged["DUEXTTAU_area_weighted_mean"],merged["mcd19a2_dust_model_share_of_strict_pct"]),
    "first_differences":corr(merged["DUEXTTAU_area_weighted_mean"].diff(),merged["mcd19a2_dust_model_share_of_strict_pct"].diff())}
 # Write files
 def write(name,data):
  with (OUT/name).open("x",encoding="utf-8",newline="") as f:
   w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
 write("merra2_monthly_syria_dust_metrics_29months.csv",rows)
 write("merra2_monthly_syria_dust_gridcells_29months.csv",grid_rows)
 write("merra2_monthly_dust_joined_radiance_residual_29months.csv",merged.to_dict("records"))
 summary={"status":"PASS_AUTHENTICATED_DAP4_29_MONTHLY_GRANULES","collection":COLLECTION,"collection_concept_id":CID,
  "months":months,"granules":len(granule_meta),"syria_grid_cell_centres":int(inside.sum()),"variables":VAR_INFO,
  "variable_attributes":var_attrs,"granule_metadata":granule_meta,"dap4_response_bytes":response_bytes,
  "correlations":metrics,
  "method":"MERRA-2 monthly aerosol diagnostics were retrieved through the current Earthdata CMR DAP4 service as spatial subsets only (one monthly time record, 13x13 grid indices). Syria ADM0 cell centres were selected and weighted by cos(latitude). Monthly MERRA-2 values are merged one-to-one with the existing 29-month NOAA-20 minus SNPP residual screen.",
  "interpretation_limits":["MERRA-2 is assimilated model reanalysis, not ground truth.","Monthly DUEXTTAU is a dust-specific AOT indicator but cannot resolve short-lived daily dust plumes; the eight-date hourly 72-hour analysis remains the event-scale complement.","DUANGSTR is the modelled dust Angstrom parameter at 470-870 nm, not a directly measured total-aerosol Angstrom exponent.","The monthly screen is a 29-month national association test; weak correlation does not exclude localized or short-lived dust effects.","No production data or correction factors were modified."]}
 (OUT/"merra2_monthly_dust_29months_summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False,default=safe),encoding="utf-8")
 md=["# MERRA-2 monthly dust reference — 29-month Syria comparison","","- Collection: M2TMNXAER.5.12.4, monthly aerosol diagnostics.",
 "- Variables: DUEXTTAU, DUANGSTR, DUCMASS, DUSMASS, DUEXTT25, DUCMASS25.",
 "- Retrieved 29 monthly spatial subsets through the current Earthdata CMR DAP4 service; no full global granules downloaded.",
 "- 59 Syria ADM0 grid-cell centres; area weighting by cos(latitude).",
 "- Joined one-to-one with the existing 29-month NOAA-20 minus SNPP monthly residual screen.","",
 "## Main correlation results"]
 for rv in residual_vars:
  md += ["",f"### {rv}","| MERRA-2 variable | Spearman rho (levels) | Spearman rho (first differences) |","|---|---:|---:|"]
  for av in aerosol_vars:
   z=metrics[rv][av]
   md.append(f"| {av} | {z['monthly_levels']['spearman_rho']} | {z['first_differences']['spearman_rho']} |")
 md += ["","## Interpretation limits","","MERRA-2 is a coarse-grid reanalysis, not independent ground truth. Monthly associations test national co-variation, not pixel-level or event-scale causality. Interpret weak correlations as no evidence of a national monthly association in this sample, not proof that dust has no local effect. The separate eight-date hourly analysis tracks prior/event/next-day dust evolution."]
 (OUT/"README.md").write_text("\n".join(md)+"\n",encoding="utf-8")
 print(json.dumps({"out":str(OUT),"status":summary["status"],"months":len(months),"granules":len(granule_meta),"syria_cells":int(inside.sum()),
  "all_valid_bias_DUEXTTAU":metrics[residual_vars[0]]["DUEXTTAU_area_weighted_mean"],
  "strict_bias_DUEXTTAU":metrics[residual_vars[1]]["DUEXTTAU_area_weighted_mean"]},ensure_ascii=False))
if __name__=="__main__":main()

