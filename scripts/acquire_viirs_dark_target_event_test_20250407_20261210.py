from __future__ import annotations
import hashlib,json,shutil
from pathlib import Path
from urllib.parse import urlparse
import requests,h5py,numpy as np
ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
ENV=ROOT/".env"
OUT=ROOT/"data/raw/aerosol/viirs_dark_target_event_test_20250407_20261210"
FILES=[
 ("SNPP","AERDT_L2_VIIRS_SNPP.A2025097.0924.021.2025213010730.nc"),
 ("NOAA20","AERDT_L2_VIIRS_NOAA20.A2025097.0948.021.2025211031352.nc")]
if OUT.exists(): raise FileExistsError(f"Refusing existing output directory: {OUT}")
token=""
for line in ENV.read_text(encoding="utf-8-sig").splitlines():
 s=line.strip()
 if s and not s.startswith("#") and "=" in s:
  k,v=s.split("=",1)
  if k.strip()=="EARTHDATA_TOKEN":token=v.strip().strip('"').strip("'")
if not token: raise RuntimeError("Existing EARTHDATA_TOKEN missing")
session=requests.Session();session.headers.update({"Authorization":f"Bearer {token}"})
records=[];planned=0
for sat,name in FILES:
 product=f"AERDT_L2_VIIRS_{sat}";url=f"https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5201/{product}/2025/097/{name}"
 h=session.head(url,allow_redirects=True,timeout=60);host=urlparse(h.url).hostname or "";ctype=h.headers.get("Content-Type","").lower();size=int(h.headers.get("Content-Length","0") or 0)
 if h.status_code!=200 or host!="ladsweb.modaps.eosdis.nasa.gov" or "text/html" in ctype or size<=0:raise RuntimeError(f"HEAD failed {name}: {h.status_code} {host} {ctype} {size}")
 records.append({"satellite":sat,"product":product,"filename":name,"url":url,"head_status":h.status_code,"head_host":host,"content_type":ctype,"content_length_bytes":size});planned+=size
free=shutil.disk_usage(ROOT).free
if free-planned<1_500_000_000:raise RuntimeError(f"Disk safety floor breach: free={free}, planned={planned}")
OUT.mkdir(parents=False,exist_ok=False)
for rec in records:
 target=OUT/rec["filename"];part=target.with_suffix(target.suffix+".part")
 r=session.get(rec["url"],allow_redirects=True,stream=True,timeout=(60,180))
 if r.status_code!=200 or "text/html" in r.headers.get("Content-Type","").lower():raise RuntimeError(f"GET failed {rec['filename']}: {r.status_code}")
 with part.open("xb") as f:
  for chunk in r.iter_content(1024*1024):
   if chunk:f.write(chunk)
 size=part.stat().st_size;sig=part.open("rb").read(8)
 if size!=rec["content_length_bytes"] or sig!=bytes.fromhex("894844460d0a1a0a"):raise RuntimeError(f"Integrity failure {rec['filename']}: {size} {sig.hex()}")
 digest=hashlib.sha256(part.read_bytes()).hexdigest();part.replace(target)
 with h5py.File(target,"r") as f:
  attrs={}
  for k in ["time_coverage_start","time_coverage_end","platform","product_version","ShortName","LocalGranuleID","input_files","l1_version","l1_lut_version"]:
   if k in f.attrs:
    v=f.attrs[k];attrs[k]=v.decode("utf-8","replace") if isinstance(v,bytes) else str(v)
  names=[]
  def visit(n,o):
   if isinstance(o,h5py.Dataset):names.append(n)
  f.visititems(visit)
 rec.update({"download_status":r.status_code,"final_host":urlparse(r.url).hostname,"download_content_type":r.headers.get("Content-Type"),
  "downloaded_size_bytes":size,"sha256":digest,"hdf5_signature":sig.hex(),"global_attributes":attrs,"dataset_names":names,"status":"VERIFIED",
  "path":str(target.relative_to(ROOT))})
 (OUT/(rec["filename"]+".metadata.json")).write_text(json.dumps({k:v for k,v in rec.items() if k!="url"}|{"source_url":rec["url"]},indent=2,ensure_ascii=False),encoding="utf-8")
summary={"product":"VIIRS Dark Target Aerosol L2 V2.1 / ArchiveSet 5201","date":"2025-04-07",
 "status":"COMPLETE_VERIFIED_TWO_PLATFORM_TEST","method":"One SNPP and one NOAA-20 granule matching the exact UTC start times of the already acquired Deep Blue test granules; downloaded from LAADS with the existing Earthdata token.",
 "planned_bytes":planned,"free_bytes_before":free,"safety_floor_bytes":1_500_000_000,"files":records,
 "interpretation_limit":"Dark Target land retrieval is designed for vegetated/dark-soiled surfaces and is not expected to retrieve reliably over bright desert; comparison is restricted to QA-valid common cells where available."}
(OUT/"acquisition_report.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding="utf-8")
print(json.dumps({"out":str(OUT),"status":summary["status"],"files":[{"satellite":x["satellite"],"filename":x["filename"],"bytes":x["downloaded_size_bytes"],"time":x["global_attributes"].get("time_coverage_start"),"datasets":x["dataset_names"]} for x in records]},ensure_ascii=False))

