from __future__ import annotations
import json,hashlib,shutil,datetime as dt
from pathlib import Path
from urllib.parse import urlparse
import requests,h5py
ROOT=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
ENV=ROOT/".env"
SEL=ROOT/"outputs/new_study_2026/aerosol_8date_granule_selection_matched_20261210/matched_pairs.json"
DB_PILOT=ROOT/"data/raw/aerosol/viirs_deep_blue_event_test_20250407_20261210"
DT_PILOT=ROOT/"data/raw/aerosol/viirs_dark_target_event_test_20250407_20261210"
OUT=ROOT/"data/raw/aerosol/viirs_deepblue_darktarget_8date_20250407_20250528_20261210"
if OUT.exists():raise FileExistsError(OUT)
token=""
for line in ENV.read_text(encoding="utf-8-sig").splitlines():
 s=line.strip()
 if s and not s.startswith("#") and "=" in s:
  k,v=s.split("=",1)
  if k.strip()=="EARTHDATA_TOKEN":token=v.strip().strip('"').strip("'")
if not token:raise RuntimeError("EARTHDATA_TOKEN missing")
selection=json.loads(SEL.read_text(encoding="utf-8"))["dates"]
items=[]
for day in selection:
 date=dt.date.fromisoformat(day["date"]);doy=date.timetuple().tm_yday;doystr=f"{date.year}{doy:03d}"
 for sat in ["SNPP","NOAA20"]:
  for algo,key in [("AERDB","deepblue_v21_file"),("AERDT","darktarget_v21_file")]:
   name=day[sat][key]
   if not name:raise RuntimeError(f"Missing selected file {day['date']} {sat} {algo}")
   product=f"{algo}_L2_VIIRS_{sat}"
   url=f"https://ladsweb.modaps.eosdis.nasa.gov/archive/allData/5201/{product}/{date.year}/{doy:03d}/{name}"
   pilot=(DB_PILOT if algo=="AERDB" else DT_PILOT)/name
   reuse=day["date"]=="2025-04-07" and pilot.is_file()
   items.append({"date":day["date"],"satellite":sat,"algorithm":algo,"product":product,"filename":name,"url":url,
    "reuse_existing":reuse,"existing_path":str(pilot) if reuse else None,
    "time_difference_platform_pair_minutes":day["time_difference_minutes"]})
session=requests.Session();session.headers.update({"Authorization":f"Bearer {token}"})
planned=0
for x in items:
 if x["reuse_existing"]:
  x["content_length_bytes"]=x["existing_path"] and Path(x["existing_path"]).stat().st_size
  x["head_status"]="REUSED_VERIFIED_PILOT"
 else:
  h=session.head(x["url"],allow_redirects=True,timeout=60);host=urlparse(h.url).hostname or "";ctype=h.headers.get("Content-Type","").lower();size=int(h.headers.get("Content-Length","0") or 0)
  if h.status_code!=200 or host!="ladsweb.modaps.eosdis.nasa.gov" or "text/html" in ctype or size<=0:
   raise RuntimeError(f"HEAD failed {x['filename']}: HTTP {h.status_code} host={host} type={ctype} size={size}")
  x.update({"head_status":h.status_code,"head_host":host,"content_type":ctype,"content_length_bytes":size})
 planned+=x["content_length_bytes"]
free=shutil.disk_usage(ROOT).free
if free-planned<1_500_000_000:raise RuntimeError(f"Disk safety floor breach: free={free}, planned={planned}, floor=1500000000")
OUT.mkdir(parents=False,exist_ok=False)
for x in items:
 target=OUT/x["filename"]
 if target.exists() or target.with_suffix(target.suffix+".part").exists():raise FileExistsError(target)
 if x["reuse_existing"]:
  shutil.copy2(x["existing_path"],target)
  method="copied_from_verified_pilot"
 else:
  r=session.get(x["url"],allow_redirects=True,stream=True,timeout=(60,180))
  host=urlparse(r.url).hostname or "";ctype=r.headers.get("Content-Type","").lower()
  if r.status_code!=200 or "text/html" in ctype:raise RuntimeError(f"GET failed {x['filename']}: HTTP{r.status_code} host={host} type={ctype}")
  part=target.with_suffix(target.suffix+".part")
  with part.open("xb") as f:
   for chunk in r.iter_content(1024*1024):
    if chunk:f.write(chunk)
  with part.open("rb") as f:sig=f.read(8)
  actual=part.stat().st_size
  if actual!=x["content_length_bytes"] or sig!=bytes.fromhex("894844460d0a1a0a"):
   raise RuntimeError(f"Integrity failure {x['filename']}: size={actual}/{x['content_length_bytes']} sig={sig.hex()}")
  part.replace(target);method="downloaded_from_laads"
 with target.open("rb") as f:sig=f.read(8)
 h=hashlib.sha256()
 with target.open("rb") as f:
  for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
 with h5py.File(target,"r") as f:
  attrs={}
  for k in ["time_coverage_start","time_coverage_end","platform","product_version","ShortName","LocalGranuleID","l1_version","l1_lut_version"]:
   if k in f.attrs:
    v=f.attrs[k];attrs[k]=v.decode("utf-8","replace") if isinstance(v,bytes) else str(v)
  if "time_coverage_start" not in attrs or "time_coverage_end" not in attrs:
   raise RuntimeError(f"Missing temporal metadata in {x['filename']}")
 x.update({"path":str(target.relative_to(ROOT)),"size_bytes":target.stat().st_size,"sha256":h.hexdigest(),
  "hdf5_signature":sig.hex(),"global_attributes":attrs,"acquisition_method":method,"status":"VERIFIED"})
manifest={"dataset":"VIIRS Deep Blue and Dark Target L2 C2.1 paired eight-date Syria sample",
 "dates":[x["date"] for x in selection],"archive_set":5201,"product_version_expected":"2.1",
 "status":"COMPLETE_VERIFIED" if len(items)==32 and all(x["status"]=="VERIFIED" for x in items) else "INCOMPLETE",
 "granule_selection":"CMR C2.0 spatial granules were used only to identify candidate orbit slots; for each date the SNPP/NOAA-20 pair within 30 minutes maximizing the minimum Syria footprint intersection was selected. Both C2.1 AERDB and AERDT files were required in the LAADS 5201 archive index. Actual C2.1 files were verified after acquisition.",
 "planned_bytes":planned,"free_bytes_before":free,"safety_floor_bytes":1_500_000_000,
 "selected_platform_pair_times":[{"date":x["date"],"SNPP":x["SNPP"]["hhmm"],"NOAA20":x["NOAA20"]["hhmm"],"difference_minutes":x["time_difference_minutes"]} for x in selection],
 "files":items,"raw_sources_modified":False,"production_outputs_modified":False}
(OUT/"acquisition_manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
print(json.dumps({"out":str(OUT),"status":manifest["status"],"file_count":len(items),"planned_bytes":planned,
 "downloaded":sum(x["acquisition_method"]=="downloaded_from_laads" for x in items),
 "copied":sum(x["acquisition_method"]=="copied_from_verified_pilot" for x in items),
 "time_pairs":manifest["selected_platform_pair_times"]},ensure_ascii=False))

