from __future__ import annotations
import json,re,datetime as dt
from pathlib import Path
import requests
from shapely.geometry import shape,Polygon
from pyproj import Transformer
ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
ENV=ROOT/".env"
GEO=ROOT/"data/raw/new_study_2026/boundaries/geoBoundaries-SYR-ADM0.geojson"
OUT=ROOT/"outputs/new_study_2026/aerosol_8date_granule_selection_20261210_v2"
DATES=["2025-04-07","2025-04-14","2025-04-21","2025-04-28","2025-05-07","2025-05-14","2025-05-21","2025-05-28"]
if OUT.exists():raise FileExistsError(OUT)
token=""
for line in ENV.read_text(encoding="utf-8-sig").splitlines():
 s=line.strip()
 if s and not s.startswith("#") and "=" in s:
  k,v=s.split("=",1)
  if k.strip()=="EARTHDATA_TOKEN":token=v.strip().strip('"').strip("'")
if not token:raise RuntimeError("EARTHDATA_TOKEN missing")
geom=shape(json.loads(GEO.read_text(encoding="utf-8"))["features"][0]["geometry"])
tr=Transformer.from_crs("EPSG:4326","EPSG:6933",always_xy=True)
from shapely.ops import transform as shp_transform
syria_eq=shp_transform(tr.transform,geom)
sess=requests.Session();sess.headers.update({"Authorization":f"Bearer {token}"})
records=[]
for day in DATES:
 date=dt.date.fromisoformat(day);doy=date.timetuple().tm_yday;doystr=f"{date.year}{doy:03d}"
 for sat in ["SNPP","NOAA20"]:
  short=f"AERDB_L2_VIIRS_{sat}"
  q={"short_name":short,"version":"2","temporal":f"{day}T00:00:00Z,{(date+dt.timedelta(days=1)).isoformat()}T00:00:00Z",
     "bounding_box":"35.7,32.3,42.4,37.4","page_size":200}
  r=requests.get("https://cmr.earthdata.nasa.gov/search/granules.umm_json",params=q,timeout=60)
  r.raise_for_status(); items=r.json().get("items",[])
  listing={}
  for prod in [f"AERDB_L2_VIIRS_{sat}",f"AERDT_L2_VIIRS_{sat}"]:
   u=f"https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5201/{prod}/{date.year}/{doy:03d}/"
   x=sess.get(u,timeout=60)
   if x.status_code!=200 or "text/html" not in x.headers.get("Content-Type","").lower():
    raise RuntimeError(f"LAADS index failed {prod} {day}: HTTP{x.status_code} {x.headers.get('Content-Type')}")
   pat=rf"({prod}\.A{doystr}\.\d{{4}}\.021\.\d+\.nc)"
   listing[prod]=sorted(set(re.findall(pat,x.text)))
  candidates=[]
  for it in items:
   umm=it.get("umm",{});te=umm.get("TemporalExtent",{}).get("RangeDateTime",{})
   begin=te.get("BeginningDateTime","")
   if not begin:continue
   hhmm=begin[11:13]+begin[14:16]
   spatial=umm.get("SpatialExtent",{}).get("HorizontalSpatialDomain",{}).get("Geometry",{})
   polys=spatial.get("GPolygons",[])
   area=0.0
   for gp in polys:
    pts=gp.get("Boundary",{}).get("Points",[])
    if len(pts)>=4:
     poly=Polygon([(float(p["Longitude"]),float(p["Latitude"])) for p in pts])
     if poly.is_valid:
      area+=shp_transform(tr.transform,poly).intersection(syria_eq).area
   dbnames=[x for x in listing[f"AERDB_L2_VIIRS_{sat}"] if x.startswith(f"AERDB_L2_VIIRS_{sat}.A{doystr}.{hhmm}.")]
   dtnames=[x for x in listing[f"AERDT_L2_VIIRS_{sat}"] if x.startswith(f"AERDT_L2_VIIRS_{sat}.A{doystr}.{hhmm}.")]
   candidates.append({"satellite":sat,"date":day,"hhmm":hhmm,"cmr_granule_ur":umm.get("GranuleUR"),
    "begin_utc":begin,"end_utc":te.get("EndingDateTime"),"syria_footprint_intersection_km2":area/1e6,
    "deepblue_v21_file":dbnames[0] if dbnames else None,"darktarget_v21_file":dtnames[0] if dtnames else None,
    "both_v21_products_available":bool(dbnames and dtnames)})
  # Prefer same-time DB+DT v2.1 pair, then largest Syria intersection.
  paired=[x for x in candidates if x["both_v21_products_available"]]
  eligible=paired if paired else [x for x in candidates if x["deepblue_v21_file"]]
  best=max(eligible,key=lambda x:x["syria_footprint_intersection_km2"]) if eligible else None
  records.append({"date":day,"satellite":sat,"cmr_v2_candidates":len(candidates),"v21_candidate_count":len(eligible),
   "best_candidate":best,"all_candidates":sorted(candidates,key=lambda x:x["syria_footprint_intersection_km2"],reverse=True)})
OUT.mkdir(parents=False,exist_ok=False)
(OUT/"selection.json").write_text(json.dumps({"date_sample":DATES,"collection_used_for_spatial_footprints":"AERDB VIIRS C2.0 CMR spatial granules; file acquisition targets VIIRS AERDB/AERDT C2.1 ArchiveSet 5201",
 "selection_method":"For each date/platform, rank CMR granule footprints by equal-area intersection with exact Syria ADM0 polygon; prefer same HHMM with both AERDB and AERDT C2.1 files present in LAADS archive index.",
 "records":records},indent=2,ensure_ascii=False),encoding="utf-8")
import csv
with (OUT/"selection.csv").open("x",encoding="utf-8",newline="") as f:
 fields=["date","satellite","cmr_v2_candidates","v21_candidate_count","best_hhmm","intersection_km2","deepblue_file","darktarget_file"]
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
 for x in records:
  b=x["best_candidate"] or {}
  w.writerow({"date":x["date"],"satellite":x["satellite"],"cmr_v2_candidates":x["cmr_v2_candidates"],"v21_candidate_count":x["v21_candidate_count"],
   "best_hhmm":b.get("hhmm"),"intersection_km2":b.get("syria_footprint_intersection_km2"),"deepblue_file":b.get("deepblue_v21_file"),"darktarget_file":b.get("darktarget_v21_file")})
print(json.dumps({"out":str(OUT),"selection":[{"date":x["date"],"satellite":x["satellite"],"cmr_candidates":x["cmr_v2_candidates"],"chosen":x["best_candidate"]} for x in records]},ensure_ascii=False))

