from __future__ import annotations
import csv, json, importlib.util, io
from contextlib import redirect_stdout
from collections import defaultdict
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
INVENTORY=ROOT/'data/readiness/project_closure_2026_11/mcd19a2_8day_sample_cmr_inventory_2023_2025.json'
RAW=ROOT/'data/raw/aerosol/mcd19a2_8day_sample_2023_2025'
OUT=ROOT/'data/readiness/project_closure_2026_11/mcd19a2_8day_sample_2023_2025'
GOV_COUNT_FIELDS=("aod_qa_valid_records","aod_best_quality_records","glint_flagged_best_quality_records","aod047_guide_valid_records","aod055_guide_valid_records","aod047_file_attribute_valid_records","aod055_file_attribute_valid_records","aod047_guide_only_records","aod055_guide_only_records","strict_clear_land_best_records","strict_file_attribute_range_records","strict_guide_range_records","strict_range_policy_difference_records","background_model_valid_records","smoke_model_valid_records","dust_model_valid_records","reserved_model_valid_records","dust_model_best_quality_records","dust_model_best_records","dust_model_guide_range_records","smoke_model_best_records","background_model_best_records","aod047_negative_valid_records","orbit_count")
ORBIT_COUNT_FIELDS=("aod_qa_valid_records","aod_best_quality_records","glint_flagged_best_quality_records","strict_clear_land_best_records","strict_file_attribute_range_records","strict_guide_range_records","dust_model_valid_records","smoke_model_valid_records","background_model_valid_records","dust_model_best_quality_records","dust_model_best_records","dust_model_guide_range_records","smoke_model_best_records","background_model_best_records")
SUMMARY_FIELDS={"aod_qa_valid_records":"syria_aod_qa_valid_records","aod_best_quality_records":"syria_aod_best_quality_records","glint_flagged_best_quality_records":"syria_glint_flagged_best_quality_records","aod047_guide_valid_records":"syria_aod047_guide_valid_records","aod055_guide_valid_records":"syria_aod055_guide_valid_records","strict_clear_land_best_records":"syria_strict_clear_land_best_records","strict_file_attribute_range_records":"syria_strict_file_attribute_range_records","strict_range_policy_difference_records":"syria_strict_range_policy_difference_records","dust_model_valid_records":"syria_dust_model_valid_records","smoke_model_valid_records":"syria_smoke_model_valid_records","background_model_valid_records":"syria_background_model_valid_records","reserved_model_valid_records":"syria_reserved_model_valid_records","dust_model_best_quality_records":"syria_dust_model_best_quality_records","dust_model_best_records":"syria_dust_model_best_records","dust_model_guide_range_records":"syria_dust_model_guide_range_records","smoke_model_best_records":"syria_smoke_model_best_records","background_model_best_records":"syria_background_model_best_records"}

def read_csv(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write_csv(p,rows):
 if not rows:return
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
 inv=json.loads(INVENTORY.read_text(encoding='utf-8')); dates=sorted({x['date'] for x in inv['granules']})
 if len(dates)!=116:raise SystemExit(f'Expected 116 sample dates, found {len(dates)}')
 spec=importlib.util.spec_from_file_location('mcd19a2_sample_audit',ROOT/'scripts/audit_mcd19a2_8day_sample.py')
 audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
 OUT.mkdir(parents=True,exist_ok=True)
 daily_gov=[]; daily_nat=[]; metadata=[]; errors=[]
 for i,date in enumerate(dates,1):
  day_out=OUT/date;day_out.mkdir(parents=True,exist_ok=True)
  tag=date.replace('-','_')
  gp=day_out/f'mcd19a2_sample_{tag}_syria_governorates_v1.csv'
  op=day_out/f'mcd19a2_sample_{tag}_syria_orbit_governorates_v1.csv'
  jp=day_out/f'mcd19a2_sample_{tag}_syria_summary_v1.json'
  if not (gp.exists() and op.exists() and jp.exists()):
   if any(x.exists() for x in (gp,op,jp)):raise SystemExit(f'Partial prior outputs for {date}; inspect before rerun')
   audit.DATE=date;audit.DATE_DOY=datetime.strptime(date,'%Y-%m-%d').strftime('%Y%j');audit.RAW=RAW;audit.OUT=day_out
   with redirect_stdout(io.StringIO()):audit.main()
  gov=read_csv(gp);orb=read_csv(op);summary=json.loads(jp.read_text(encoding='utf-8'))
  if len(gov)!=14:errors.append(f'{date}: expected 14 governorates, found {len(gov)}')
  for field,summary_field in SUMMARY_FIELDS.items():
   total=sum(int(r[field]) for r in gov); expected=int(summary[summary_field])
   if total!=expected:errors.append(f'{date}: {field} governorate sum {total} != {expected}')
  for g in gov:
   related=[r for r in orb if r['adm1_pcode']==g['adm1_pcode']]
   if not related:errors.append(f"{date}: no orbit rows for {g['adm1_pcode']}");continue
   if int(g['pixel_orbit_records'])!=sum(int(r['footprint_pixels']) for r in related):errors.append(f"{date}: pixel/orbit mismatch {g['adm1_pcode']}")
   for field in ORBIT_COUNT_FIELDS:
    if int(g[field])!=sum(int(r[field]) for r in related):errors.append(f"{date}: {field} orbit mismatch {g['adm1_pcode']}")
   g['date']=date;daily_gov.append(g)
  daily_nat.append({'date':date,'sample_month':date[:7],'governorates':len(gov),'syria_footprint_pixels':summary['syria_footprint_pixels'],'syria_pixel_orbit_records':summary['syria_pixel_orbit_records'],**{k:int(summary[v]) for k,v in SUMMARY_FIELDS.items()},'syria_aod047_sum':sum(float(r['aod047_sum']) for r in gov),'syria_aod055_sum':sum(float(r['aod055_sum']) for r in gov),'syria_mean_aod047_strict':(sum(float(r['aod047_sum']) for r in gov)/sum(int(r['strict_clear_land_best_records']) for r in gov)) if sum(int(r['strict_clear_land_best_records']) for r in gov) else None,'syria_mean_aod055_strict':(sum(float(r['aod055_sum']) for r in gov)/sum(int(r['strict_clear_land_best_records']) for r in gov)) if sum(int(r['strict_clear_land_best_records']) for r in gov) else None,'syria_dust_model_share_of_strict_pct':(100*sum(int(r['dust_model_best_records']) for r in gov)/sum(int(r['strict_clear_land_best_records']) for r in gov)) if sum(int(r['strict_clear_land_best_records']) for r in gov) else None})
  metadata.extend(summary.get('granules',[]))
  if i%4==0:print(f'ANALYZED {i}/{len(dates)} dates',flush=True)
 if errors:raise SystemExit('ROLLUP_RECONCILIATION_ERRORS '+json.dumps(errors[:30]))
 # Monthly governorate aggregation from sample-day orbit records.
 groups=defaultdict(list)
 for r in daily_gov:groups[(r['date'][:7],r['adm1_pcode'])].append(r)
 monthly_gov=[]
 for (month,pcode),rows in sorted(groups.items()):
  strict=sum(int(x['strict_clear_land_best_records']) for x in rows)
  dust=sum(int(x['dust_model_best_records']) for x in rows)
  rec={'month':month,'adm1_pcode':pcode,'governorate_en':rows[0]['governorate_en'],'sample_dates':len(rows),'expected_sample_dates':4,'sample_date_coverage_fraction':len(rows)/4}
  for f in GOV_COUNT_FIELDS:rec[f]=sum(int(x[f]) for x in rows)
  rec['pixel_orbit_records']=sum(int(x['pixel_orbit_records']) for x in rows)
  rec['aod047_sum']=sum(float(x['aod047_sum']) for x in rows);rec['aod055_sum']=sum(float(x['aod055_sum']) for x in rows)
  rec['mean_aod047_strict']=rec['aod047_sum']/strict if strict else None
  rec['mean_aod055_strict']=rec['aod055_sum']/strict if strict else None
  rec['dust_model_share_of_strict_pct']=100*dust/strict if strict else None
  rec['aod047_min_raw']=min((int(x['aod047_min_raw']) for x in rows if x['aod047_min_raw'] not in ('',None)),default=None)
  rec['aod047_max_raw']=max((int(x['aod047_max_raw']) for x in rows if x['aod047_max_raw'] not in ('',None)),default=None)
  monthly_gov.append(rec)
 # National monthly rows are exact sums of governorates.
 by_month=defaultdict(list)
 for r in monthly_gov:by_month[r['month']].append(r)
 monthly_nat=[]
 for month,rows in sorted(by_month.items()):
  strict=sum(int(x['strict_clear_land_best_records']) for x in rows);dust=sum(int(x['dust_model_best_records']) for x in rows)
  rec={'month':month,'governorates':len(rows),'sample_dates':min(int(x['sample_dates']) for x in rows),'expected_sample_dates':4}
  for f in GOV_COUNT_FIELDS:rec[f]=sum(int(x[f]) for x in rows)
  rec['pixel_orbit_records']=sum(int(x['pixel_orbit_records']) for x in rows)
  rec['aod047_sum']=sum(float(x['aod047_sum']) for x in rows);rec['aod055_sum']=sum(float(x['aod055_sum']) for x in rows)
  rec['mean_aod047_strict']=rec['aod047_sum']/strict if strict else None
  rec['mean_aod055_strict']=rec['aod055_sum']/strict if strict else None
  rec['dust_model_share_of_strict_pct']=100*dust/strict if strict else None
  monthly_nat.append(rec)
 write_csv(OUT/'mcd19a2_8day_sample_daily_governorate_2023_2025.csv',daily_gov)
 write_csv(OUT/'mcd19a2_8day_sample_daily_national_2023_2025.csv',daily_nat)
 write_csv(OUT/'mcd19a2_8day_sample_monthly_governorate_2023_2025.csv',monthly_gov)
 write_csv(OUT/'mcd19a2_8day_sample_monthly_national_2023_2025.csv',monthly_nat)
 (OUT/'mcd19a2_8day_sample_granule_metadata_2023_2025.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
 report={'product':'NASA MAIAC MCD19A2 Collection 6.1','period':inv['period'],'sampling_rule':inv['sampling_rule'],'sample_dates':len(dates),'granules_expected':232,'granules_audited':len(metadata),'governorate_daily_rows':len(daily_gov),'national_daily_rows':len(daily_nat),'governorate_monthly_rows':len(monthly_gov),'national_monthly_rows':len(monthly_nat),'rollup_validation_errors':len(errors),'rollup_validation_examples':errors[:20],'limitations':['Four dates per month are a systematic sample, not a full daily record or a monthly mean of all days.','MCD19A2 aerosol model classification is algorithmic and is not ground truth for mineral dust.','CAMS/MERRA-2 or independent aerosol observations are still needed for residual validation.','AOD QA and per-granule valid_range policy follow the existing audited single-date pilot.','No VIIRS production corrections are made by this analysis.']}
 (OUT/'mcd19a2_8day_sample_summary_2023_2025.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print('FINAL_SAMPLE_AUDIT',json.dumps(report,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
