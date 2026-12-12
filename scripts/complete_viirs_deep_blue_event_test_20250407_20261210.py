from __future__ import annotations
import hashlib,json,shutil
from pathlib import Path
from urllib.parse import urlparse
import requests,h5py,numpy as np
from shapely.geometry import shape
from shapely import contains_xy

ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
OUT=ROOT/"data/raw/aerosol/viirs_deep_blue_event_test_20250407_20261210"
ENV=ROOT/".env"
BOUNDARY=ROOT/"data/raw/new_study_2026/boundaries/geoBoundaries-SYR-ADM0.geojson"
if not OUT.is_dir(): raise FileNotFoundError(OUT)
if (OUT/"acquisition_report.json").exists(): raise FileExistsError("Refusing to overwrite acquisition report")
token=""
for line in ENV.read_text(encoding="utf-8-sig").splitlines():
 s=line.strip()
 if s and not s.startswith("#") and "=" in s:
  k,v=s.split("=",1)
  if k.strip()=="EARTHDATA_TOKEN": token=v.strip().strip('"').strip("'")
if not token: raise RuntimeError("Existing EARTHDATA_TOKEN missing")
geom=shape(json.loads(BOUNDARY.read_text(encoding="utf-8"))["features"][0]["geometry"])
session=requests.Session();session.headers.update({"Authorization":f"Bearer {token}"})
records=[
 {"satellite":"SNPP","filename":"AERDB_L2_VIIRS_SNPP.A2025097.0924.021.2026022084859.nc"},
 {"satellite":"NOAA20","filename":"AERDB_L2_VIIRS_NOAA20.A2025097.0948.021.2026185075542.nc"},
]
# Download the NOAA-20 companion file; preserve the already verified SNPP test file.
for rec in records:
 product=f"AERDB_L2_VIIRS_{rec['satellite']}"
 rec["product"]=product
 rec["url"]=f"https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5201/{product}/2025/097/{rec['filename']}"
 target=OUT/rec["filename"]
 if rec["satellite"]=="NOAA20":
  if target.exists() or target.with_suffix(target.suffix+".part").exists(): raise FileExistsError(target)
  h=session.head(rec["url"],allow_redirects=True,timeout=60)
  host=urlparse(h.url).hostname or "";ctype=h.headers.get("Content-Type","").lower()
  size=int(h.headers.get("Content-Length","0") or 0)
  if h.status_code!=200 or host!="ladsweb.modaps.eosdis.nasa.gov" or "text/html" in ctype or size<=0:
   raise RuntimeError(f"NOAA20 HEAD failed: HTTP {h.status_code}, host={host}, type={ctype}, size={size}")
  free=shutil.disk_usage(ROOT).free
  if free-size<1_500_000_000: raise RuntimeError(f"Disk safety floor breach: free={free}, need={size}")
  part=target.with_suffix(target.suffix+".part")
  r=session.get(rec["url"],allow_redirects=True,stream=True,timeout=(60,180))
  final_host=urlparse(r.url).hostname or "";gtype=r.headers.get("Content-Type","").lower()
  if r.status_code!=200 or "text/html" in gtype: raise RuntimeError(f"NOAA20 GET failed: HTTP {r.status_code}, host={final_host}, type={gtype}")
  with part.open("xb") as f:
   for chunk in r.iter_content(1024*1024):
    if chunk:f.write(chunk)
  sig=part.open("rb").read(8);actual=part.stat().st_size
  if actual!=size or sig!=bytes.fromhex("894844460d0a1a0a"): raise RuntimeError(f"NOAA20 file integrity failed: size={actual}/{size}, signature={sig.hex()}")
  part.replace(target)
 # Verify each file and extract exact SDS using root-level dataset names.
 if not target.is_file(): raise FileNotFoundError(target)
 digest=hashlib.sha256(target.read_bytes()).hexdigest()
 with h5py.File(target,"r") as f:
  attrs={}
  for k in ["time_coverage_start","time_coverage_end","platform","product_version","ShortName","LocalGranuleID","input_files","l1_version","l1_lut_version"]:
   if k in f.attrs:
    v=f.attrs[k];attrs[k]=v.decode("utf-8","replace") if isinstance(v,bytes) else (np.asarray(v).tolist() if isinstance(v,np.ndarray) else str(v))
  required=["Latitude","Longitude","Aerosol_Optical_Thickness_550_Land_Best_Estimate",
   "Aerosol_Optical_Thickness_QA_Flag_Land","Aerosol_Type_Land",
   "Angstrom_Exponent_Land_Best_Estimate","Algorithm_Flag_Land"]
  missing=[x for x in required if x not in f]
  if missing: raise RuntimeError(f"Required SDS missing in {rec['filename']}: {missing}")
  lat=np.asarray(f["Latitude"],dtype=np.float64);lon=np.asarray(f["Longitude"],dtype=np.float64)
  aod_ds=f["Aerosol_Optical_Thickness_550_Land_Best_Estimate"]
  aod=np.asarray(aod_ds,dtype=np.float64);qa=np.asarray(f["Aerosol_Optical_Thickness_QA_Flag_Land"],dtype=np.int16)
  typ=np.asarray(f["Aerosol_Type_Land"],dtype=np.int16);ae=np.asarray(f["Angstrom_Exponent_Land_Best_Estimate"],dtype=np.float64)
  alg=np.asarray(f["Algorithm_Flag_Land"],dtype=np.int16)
  fill=float(np.asarray(aod_ds.attrs.get("_FillValue",-9999)).ravel()[0])
  inside=contains_xy(geom,lon,lat)&np.isfinite(lat)&np.isfinite(lon)
  qa_good=inside&np.isin(qa,[2,3])&np.isfinite(aod)&(aod!=fill)&(aod>-900)
  qa3=qa_good&(qa==3);dust=qa_good&(typ==0)
  ae_good=qa_good&np.isfinite(ae)&(ae>-900)
  alg_counts={str(int(k)):int(v) for k,v in zip(*np.unique(alg[qa_good],return_counts=True))}
  rec.update({"size_bytes":target.stat().st_size,"sha256":digest,"hdf5_signature":target.open("rb").read(8).hex(),
   "global_attributes":attrs,"dataset_count":len(required),"status":"VERIFIED",
   "syria_screen":{"syria_cell_centres":int(inside.sum()),"qa2_or_qa3_valid_aod_cells":int(qa_good.sum()),
    "qa2_cells":int((qa_good&(qa==2)).sum()),"qa3_cells":int(qa3.sum()),
    "dust_model_type0_cells_qa2_or_qa3":int(dust.sum()),
    "dust_share_of_valid_pct":float(100*dust.sum()/qa_good.sum()) if qa_good.any() else None,
    "aod550_land_median":float(np.median(aod[qa_good])) if qa_good.any() else None,
    "aod550_land_p95":float(np.percentile(aod[qa_good],95)) if qa_good.any() else None,
    "angstrom_land_valid_n":int(ae_good.sum()),
    "angstrom_land_median":float(np.median(ae[ae_good])) if ae_good.any() else None,
    "algorithm_flag_counts":alg_counts}})
 sidecar=OUT/(rec["filename"]+".metadata.json")
 sidecar.write_text(json.dumps({k:v for k,v in rec.items() if k not in ["url"]}|{"source_url":rec["url"]},indent=2,ensure_ascii=False),encoding="utf-8")
summary={"product":"VIIRS Deep Blue Aerosol L2 V2.1 / ArchiveSet 5201","date":"2025-04-07",
 "status":"COMPLETE_VERIFIED_TWO_PLATFORM_TEST","method":"One CMR-selected Syria-intersecting daytime granule per platform, downloaded from LAADS using existing Earthdata token; AOD uses NASA-recommended QA=2/3 only; dust type is product classification, not ground truth.",
 "files":records,"raw_files_modified":False,"production_outputs_modified":False,
 "interpretation_limit":"Daytime aerosol retrievals provide event context and are not temporally identical to the nighttime radiance observations; no causal effect or correction is inferred."}
(OUT/"acquisition_report.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding="utf-8")
print(json.dumps({"out":str(OUT),"status":summary["status"],"files":[{"satellite":x["satellite"],"filename":x["filename"],"time":x["global_attributes"].get("time_coverage_start"),"syria":x["syria_screen"]} for x in records]},ensure_ascii=False))

