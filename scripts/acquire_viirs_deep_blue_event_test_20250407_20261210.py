from __future__ import annotations
import hashlib, json, os, re, shutil
from pathlib import Path
from urllib.parse import urlparse
import requests, h5py, numpy as np
from shapely.geometry import shape
from shapely import contains_xy

ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
ENV=ROOT/".env"
OUT=ROOT/"data/raw/aerosol/viirs_deep_blue_event_test_20250407_20261210"
BOUNDARY=ROOT/"data/raw/new_study_2026/boundaries/geoBoundaries-SYR-ADM0.geojson"
FILES=[
 ("SNPP","AERDB_L2_VIIRS_SNPP.A2025097.0924.021.2026022084859.nc"),
 ("NOAA20","AERDB_L2_VIIRS_NOAA20.A2025097.0948.021.2026185075542.nc"),
]
if OUT.exists(): raise FileExistsError(f"Refusing existing output directory: {OUT}")
if not ENV.is_file(): raise FileNotFoundError("Project .env missing")
token=""
for line in ENV.read_text(encoding="utf-8-sig").splitlines():
 s=line.strip()
 if s and not s.startswith("#") and "=" in s:
  k,v=s.split("=",1)
  if k.strip()=="EARTHDATA_TOKEN": token=v.strip().strip('"').strip("'")
if not token: raise RuntimeError("Existing EARTHDATA_TOKEN is not configured")
geom=shape(json.loads(BOUNDARY.read_text(encoding="utf-8"))["features"][0]["geometry"])
if not geom.is_valid: raise RuntimeError("Syria ADM0 boundary invalid")
session=requests.Session(); session.headers.update({"Authorization":f"Bearer {token}"})
records=[]; planned=0
for sat,name in FILES:
 product=f"AERDB_L2_VIIRS_{sat}"
 url=f"https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5201/{product}/2025/097/{name}"
 h=session.head(url,allow_redirects=True,timeout=60)
 host=urlparse(h.url).hostname or ""; ctype=h.headers.get("Content-Type","").lower()
 size=int(h.headers.get("Content-Length","0") or 0)
 if h.status_code!=200 or not (host.endswith("cloudfront.net") or host=="ladsweb.modaps.eosdis.nasa.gov") or "text/html" in ctype or size<=0:
  raise RuntimeError(f"HEAD validation failed for {name}: HTTP {h.status_code}, host={host}, type={ctype}, size={size}")
 records.append({"satellite":sat,"product":product,"filename":name,"url":url,"head_status":h.status_code,
                 "head_host":host,"content_type":ctype,"content_length_bytes":size})
 planned+=size
free=shutil.disk_usage(ROOT).free
safety_floor=1_500_000_000
if free-planned<safety_floor:
 raise RuntimeError(f"Disk safety floor would be breached: free={free}, planned={planned}, floor={safety_floor}")
OUT.mkdir(parents=False,exist_ok=False)
for rec in records:
 target=OUT/rec["filename"]; part=target.with_suffix(target.suffix+".part")
 if target.exists() or part.exists(): raise FileExistsError(target)
 r=session.get(rec["url"],allow_redirects=True,stream=True,timeout=(60,180))
 final_host=urlparse(r.url).hostname or ""; ctype=r.headers.get("Content-Type","").lower()
 if r.status_code!=200 or not (final_host.endswith("cloudfront.net") or final_host=="ladsweb.modaps.eosdis.nasa.gov") or "text/html" in ctype:
  raise RuntimeError(f"GET validation failed for {rec['filename']}: HTTP {r.status_code}, host={final_host}, type={ctype}")
 with part.open("xb") as f:
  for chunk in r.iter_content(chunk_size=1024*1024):
   if chunk: f.write(chunk)
 actual=part.stat().st_size
 with part.open("rb") as f: sig=f.read(8)
 if actual!=rec["content_length_bytes"]: raise RuntimeError(f"Size mismatch for {rec['filename']}: {actual} != {rec['content_length_bytes']}")
 if sig!=bytes.fromhex("894844460d0a1a0a"): raise RuntimeError(f"Unexpected NetCDF4/HDF5 signature: {sig.hex()}")
 digest=hashlib.sha256(part.read_bytes()).hexdigest()
 part.replace(target)
 rec.update({"download_status":r.status_code,"final_host":final_host,"download_content_type":ctype,
             "downloaded_size_bytes":actual,"sha256":digest,"hdf5_signature":sig.hex(),
             "status":"VERIFIED","path":str(target.relative_to(ROOT))})
 # inspect geolocation and the fields requested by the Deep Blue team
 with h5py.File(target,"r") as f:
  attrs={}
  for k in ["time_coverage_start","time_coverage_end","platform","product_version","ShortName","LocalGranuleID","input_files"]:
   if k in f.attrs:
    v=f.attrs[k]; attrs[k]=v.decode("utf-8","replace") if isinstance(v,bytes) else (np.asarray(v).tolist() if isinstance(v,np.ndarray) else str(v))
  datasets={}
  f.visititems(lambda n,o: datasets.setdefault(n,o.shape) if isinstance(o,h5py.Dataset) else None)
  required=["Latitude","Longitude","Aerosol_Optical_Thickness_550_Land_Best_Estimate",
            "Aerosol_Optical_Thickness_QA_Flag_Land","Aerosol_Type_Land",
            "Angstrom_Exponent_Land_Best_Estimate"]
  missing=[x for x in required if x not in datasets]
  if missing: raise RuntimeError(f"Required Deep Blue SDS missing in {rec['filename']}: {missing}")
  lat=np.asarray(f["Latitude"],dtype=np.float64); lon=np.asarray(f["Longitude"],dtype=np.float64)
  aod=np.asarray(f["Aerosol_Optical_Thickness_550_Land_Best_Estimate"],dtype=np.float64)
  qa=np.asarray(f["Aerosol_Optical_Thickness_QA_Flag_Land"],dtype=np.int16)
  typ=np.asarray(f["Aerosol_Type_Land"],dtype=np.int16)
  ae=np.asarray(f["Angstrom_Exponent_Land_Best_Estimate"],dtype=np.float64)
  inside=contains_xy(geom,lon,lat)&np.isfinite(lat)&np.isfinite(lon)
  valid=inside&np.isfinite(aod)&(aod>-900)&np.isin(qa,[2,3])
  dust=valid&(typ==0)
  rec["global_attributes"]=attrs
  rec["dataset_names"]=sorted(datasets)
  rec["syria_spatial_audit"]={"geolocated_cells_inside_syria":int(inside.sum()),
     "qa2_or_qa3_aod_valid_cells":int(valid.sum()),"qa2_cells":int((valid&(qa==2)).sum()),
     "qa3_cells":int((valid&(qa==3)).sum()),"dust_type_0_cells_qa2_or_qa3":int(dust.sum()),
     "dust_share_of_valid_pct":float(100*dust.sum()/valid.sum()) if valid.sum() else None,
     "aod550_land_best_estimate_median":float(np.median(aod[valid])) if valid.any() else None,
     "aod550_land_best_estimate_p95":float(np.percentile(aod[valid],95)) if valid.any() else None,
     "angstrom_land_best_estimate_median":float(np.median(ae[valid&np.isfinite(ae)&(ae>-900)])) if (valid&np.isfinite(ae)&(ae>-900)).any() else None,
     "angstrom_land_valid_n":int((valid&np.isfinite(ae)&(ae>-900)).sum())}
manifest={"product":"VIIRS Deep Blue Aerosol L2 V2.1 (ArchiveSet 5201)",
 "date":"2025-04-07","period_doy":"2025097","status":"COMPLETE_VERIFIED_TEST_SAMPLE",
 "method":"Two initial test granules, one per platform, selected by CMR spatial/temporal granule search against Syria bounding box; downloaded using the already configured Earthdata token.",
 "planned_bytes":planned,"free_bytes_before":free,"safety_floor_bytes":safety_floor,
 "files":records,"raw_files_modified":False,"production_outputs_modified":False}
(OUT/"acquisition_report.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
print(json.dumps({"out":str(OUT),"status":manifest["status"],"planned_bytes":planned,
 "files":[{"satellite":x["satellite"],"filename":x["filename"],"bytes":x["downloaded_size_bytes"],
 "time":x["global_attributes"].get("time_coverage_start"),"syria":x["syria_spatial_audit"]} for x in records]},ensure_ascii=False))

