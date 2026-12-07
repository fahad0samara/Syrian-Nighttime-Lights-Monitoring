from pathlib import Path
import hashlib, json
from datetime import datetime, timezone
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont
from bidi.algorithm import get_display
import arabic_reshaper
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"data/processed/release_candidate_2026_11"
OUT=ROOT/"outputs/linkedin_visuals/syria_indicator_story_29_months_2026_12_04_release1"
THRESHOLDS=(0.5,1.0,2.0)
MONTHS={1:"\u064a\u0646\u0627\u064a\u0631",2:"\u0641\u0628\u0631\u0627\u064a\u0631",3:"\u0645\u0627\u0631\u0633",4:"\u0623\u0628\u0631\u064a\u0644",5:"\u0645\u0627\u064a\u0648",6:"\u064a\u0648\u0646\u064a\u0648",7:"\u064a\u0648\u0644\u064a\u0648",8:"\u0623\u063a\u0633\u0637\u0633",9:"\u0633\u0628\u062a\u0645\u0628\u0631",10:"\u0623\u0643\u062a\u0648\u0628\u0631",11:"\u0646\u0648\u0641\u0645\u0628\u0631",12:"\u062f\u064a\u0633\u0645\u0628\u0631"}
def ar(s): return get_display(arabic_reshaper.reshape(s))
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""): h.update(b)
 return h.hexdigest()
def main():
 paths=[SRC/"national_raw_summary_29_months.csv",SRC/"pip_threshold_sensitivity_national_261_rows.csv",SRC/"national_temporal_diagnostics_29_months.csv"]
 for p in paths:
  if not p.is_file(): raise FileNotFoundError(p)
 if OUT.exists(): raise FileExistsError(f"Refusing overwrite: {OUT}")
 nat,sens,diag=[pd.read_csv(p) for p in paths]
 expected=pd.period_range("2023-01","2025-05",freq="M").astype(str).str.replace("-","_",regex=False).tolist()
 if len(nat)!=29 or nat.month.tolist()!=expected or diag.month.tolist()!=expected: raise ValueError("Expected a complete 29-month sequence")
 s=sens[sens.adm1_pcode.astype(str).str.upper().isin(["SYRIA","SY"])].copy()
 if len(s)!=261 or not s.denominator.astype(str).str.contains("all valid radiance pixels",case=False).all(): raise ValueError("National threshold rows/denominator failed")
 rows=[]
 for _,r in nat.iterrows():
  z={"month":r.month,"mean_radiance_nW_cm2_sr":float(r.mean_radiance),"median_radiance_nW_cm2_sr":float(r.median_radiance),"p95_radiance_nW_cm2_sr":float(r.p95_radiance),"valid_pixels":int(r.valid_pixels),"valid_coverage_pct":float(r.valid_coverage_pct),"positive_radiance_pixels":int(r.positive_radiance_count),"zero_radiance_pct":float(r.zero_radiance_pct)}
  sm=s[s.month==r.month]
  for t in THRESHOLDS:
   q=sm[np.isclose(sm.threshold_nw_cm2_sr.astype(float),t)]
   if len(q)!=1 or int(q.iloc[0].valid_radiance_pixels)!=int(r.valid_pixels): raise ValueError(f"Threshold denominator mismatch: {r.month}/{t}")
   z[f"share_pixels_gt_{t:g}_pct"]=float(q.iloc[0].percent_valid_pixels_above_threshold)
   z[f"pixels_gt_{t:g}"]=int(q.iloc[0].pixels_above_threshold)
  if abs(z["share_pixels_gt_1_pct"]-float(r.pip_lit_gt1_pct))>0.00015: raise ValueError(f">1% reconciliation failed: {r.month}")
  rows.append(z)
 out=pd.DataFrame(rows)
 out["mean_mom_change_pct"]=out.mean_radiance_nW_cm2_sr.pct_change()*100
 out["mean_yoy_change_pct"]=out.mean_radiance_nW_cm2_sr.pct_change(12)*100
 out["share_gt_1_yoy_change_pp"]=out.share_pixels_gt_1_pct.diff(12)
 if out.valid_coverage_pct.min()<99.9: raise ValueError("Unexpected low valid coverage")
 OUT.mkdir(parents=True,exist_ok=False)
 csvp=OUT/"syria_monthly_indicator_series_29_months.csv"
 out.to_csv(csvp,index=False,encoding="utf-8-sig",float_format="%.6f")
 labels=[ar(MONTHS[int(m[-2:])] + " " + m[:4]) for m in out.month]
 plt.rcParams.update({"font.family":"Simplified Arabic","font.size":10,"axes.unicode_minus":False})
 fig,axs=plt.subplots(3,1,figsize=(18,12),sharex=True,facecolor="#0b1020",gridspec_kw={"height_ratios":[1.1,1.0,.8]})
 for ax in axs:
  ax.set_facecolor("#111a2e"); ax.tick_params(colors="#d8deea",labelsize=8)
  for sp in ax.spines.values(): sp.set_color("#34415a")
  ax.grid(axis="y",color="#53627a",alpha=.25)
 x=np.arange(29)
 axs[0].plot(x,out.mean_radiance_nW_cm2_sr,color="#54d6c7",lw=2.6,marker="o",ms=3,label=ar("\u0627\u0644\u0645\u062a\u0648\u0633\u0637"))
 axs[0].plot(x,out.p95_radiance_nW_cm2_sr,color="#ffb454",lw=2.2,marker="o",ms=3,label=ar("\u0627\u0644\u0645\u0626\u064a\u0646 95"))
 axs[0].set_ylabel(ar("\u0627\u0644\u0625\u0634\u0639\u0627\u0639 nW/cm\u00b2/sr"),color="#d8deea"); axs[0].legend(frameon=False,labelcolor="#e8edf7",ncol=2,loc="upper left")
 axs[0].set_title(ar("\u0634\u062f\u0629 \u0627\u0644\u0625\u0636\u0627\u0621\u0629 \u0627\u0644\u0644\u064a\u0644\u064a\u0629"),loc="right",color="#f2f5fb",fontsize=14,pad=8)
 for col,c,lab in [("share_pixels_gt_1_pct","#54d6c7","\u0623\u0639\u0644\u0649 \u0645\u0646 1.0"),("share_pixels_gt_2_pct","#ffb454","\u0623\u0639\u0644\u0649 \u0645\u0646 2.0")] : axs[1].plot(x,out[col],color=c,lw=2.2,label=ar(lab))
 axs[1].set_ylabel(ar("\u0646\u0633\u0628\u0629 \u0627\u0644\u0628\u0643\u0633\u0644\u0627\u062a \u0627\u0644\u0635\u0627\u0644\u062d\u0629 %"),color="#d8deea"); axs[1].legend(frameon=False,labelcolor="#e8edf7",ncol=2,loc="upper left")
 axs[1].set_title(ar("\u0646\u0633\u0628\u0629 \u0627\u0644\u0628\u0643\u0633\u0644\u0627\u062a \u0641\u0648\u0642 \u0639\u062a\u0628\u0627\u062a \u0625\u0634\u0639\u0627\u0639 \u062a\u062d\u0644\u064a\u0644\u064a\u0629"),loc="right",color="#f2f5fb",fontsize=14,pad=8)
 mom=out.mean_mom_change_pct.to_numpy(float); axs[2].axhline(0,color="#cbd5e1",lw=1,alpha=.7)
 axs[2].bar(x,mom,width=.68,color=np.where(np.nan_to_num(mom)>=0,"#54d6c7","#ff7185"),alpha=.9)
 axs[2].set_ylabel(ar("\u0627\u0644\u062a\u063a\u064a\u0631 \u0627\u0644\u0634\u0647\u0631\u064a %"),color="#d8deea"); axs[2].set_title(ar("\u0627\u0644\u062a\u063a\u064a\u0631 \u0627\u0644\u0634\u0647\u0631\u064a \u0641\u064a \u0627\u0644\u0645\u062a\u0648\u0633\u0637"),loc="right",color="#f2f5fb",fontsize=14,pad=8)
 axs[2].set_xticks(x); axs[2].set_xticklabels(labels,rotation=55,ha="right",color="#d8deea",fontsize=7)
 fig.text(.01,.012,ar("VIIRS VNP46A3 \u2022 \u0633\u0648\u0631\u064a\u0627 \u2022 \u062a\u063a\u064a\u0631 \u0648\u0635\u0641\u064a\u060c \u0648\u0644\u064a\u0633 \u0642\u064a\u0627\u0633\u0627\u064b \u0644\u0644\u0643\u0647\u0631\u0628\u0627\u0621"),color="#9eabc1",fontsize=9)
 fig.subplots_adjust(left=.08,right=.97,top=.97,bottom=.18,hspace=.38)
 pngp=OUT/"syria_monthly_indicators_story_preview.png"; fig.savefig(pngp,dpi=180,facecolor=fig.get_facecolor()); plt.close(fig)
 # Replace Latin tick labels with Arabic month names using Pillow's RAQM shaping.
 im=Image.open(pngp).convert("RGB")
 draw=ImageDraw.Draw(im)
 draw.rectangle((250,1772,3155,1905),fill=(11,16,32))
 month_font=ImageFont.truetype(r"C:\Windows\Fonts\simpo.ttf",25,layout_engine=ImageFont.Layout.RAQM)
 month_names={1:"\\u064a\\u0646\\u0627\\u064a\\u0631",2:"\\u0641\\u0628\\u0631\\u0627\\u064a\\u0631",3:"\\u0645\\u0627\\u0631\\u0633",4:"\\u0623\\u0628\\u0631\\u064a\\u0644",5:"\\u0645\\u0627\\u064a\\u0648",6:"\\u064a\\u0648\\u0646\\u064a\\u0648",7:"\\u064a\\u0648\\u0644\\u064a\\u0648",8:"\\u0623\\u063a\\u0633\\u0637\\u0633",9:"\\u0633\\u0628\\u062a\\u0645\\u0628\\u0631",10:"\\u0623\\u0643\\u062a\\u0648\\u0628\\u0631",11:"\\u0646\\u0648\\u0641\\u0645\\u0628\\u0631",12:"\\u062f\\u064a\\u0633\\u0645\\u0628\\u0631"}
 month_x=[round(390+i*(2700/28)) for i in range(29)]
 for i,px in enumerate(month_x):
  draw.text((px,1810),month_names[(i%12)+1],font=month_font,fill=(216,222,234),anchor="mt",direction="rtl",language="ar")
 im.save(pngp,optimize=True)
 delta=float(np.max(np.abs(out.share_pixels_gt_1_pct.to_numpy()-nat.pip_lit_gt1_pct.to_numpy())))
 meta={"status":"DERIVED_INDICATOR_PREVIEW_NOT_APPROVED_FOR_SCIENTIFIC_OR_MINISTERIAL_RELEASE","created_utc":datetime.now(timezone.utc).isoformat(),"period":{"start":out.month.iloc[0],"end":out.month.iloc[-1],"months":29},"sources":{p.name:{"path":str(p.relative_to(ROOT)),"sha256":sha(p)} for p in paths},"checks":{"complete_29_month_sequence":True,"national_threshold_rows":len(s),"valid_pixel_denominators_reconciled":True,"gt1_share_matches_raw_summary":True,"max_abs_difference_percentage_points":delta,"raw_inputs_modified":False},"definitions":{"radiance":"Monthly mean and P95 in nW/cm2/sr","threshold_shares":"Percent of valid radiance pixels strictly above scenario thresholds 0.5, 1.0 and 2.0 nW/cm2/sr; valid zero retained","monthly_change":"Descriptive percent change from previous month","yoy":"Same-month prior-year descriptive comparison where 12-month lag exists"},"limitations":["Thresholds are sensitivity scenarios, not validated lit/urban/electricity classifications","Pixel share is not physical area; no km2 conversion is made","Radiance is not voltage, electricity supply hours, consumption or direct economic activity","Changes are descriptive and may reflect seasonality, atmosphere, QA, snow, calibration or sensor effects","National summary is a derived release-candidate reconstruction, not historical production backfill"],"outputs":[csvp.name,pngp.name]}
 (OUT/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps({"output_dir":str(OUT),"rows":len(out),"max_gt1_reconcile_difference_pp":delta,"highest_mean_month":out.loc[out.mean_radiance_nW_cm2_sr.idxmax(),"month"],"lowest_mean_month":out.loc[out.mean_radiance_nW_cm2_sr.idxmin(),"month"],"highest_gt1_share_month":out.loc[out.share_pixels_gt_1_pct.idxmax(),"month"],"files":[p.name for p in OUT.iterdir()]},ensure_ascii=False,indent=2))
if __name__=="__main__": main()
