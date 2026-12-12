import json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import spearmanr,pearsonr,t as student_t
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
SRC=R/"outputs/new_study_2026/merra2_monthly_dust_29months_20261210/merra2_monthly_dust_joined_radiance_residual_29months.csv"
OUT=R/"outputs/new_study_2026/merra2_duangstr_seasonality_control_20261210"
if OUT.exists():raise FileExistsError(OUT)
d=pd.read_csv(SRC);d["month_dt"]=pd.to_datetime(d["month"]+"-01");d["t"]=np.arange(len(d));d["month_of_year"]=d.month_dt.dt.month;d["year"]=d.month_dt.dt.year
def corr(x,y):
 x=np.asarray(x,float);y=np.asarray(y,float);m=np.isfinite(x)&np.isfinite(y);x=x[m];y=y[m]
 if len(x)<3:return {"n":len(x),"spearman_rho":None,"spearman_p":None,"pearson_r":None,"pearson_p":None}
 s=spearmanr(x,y);p=pearsonr(x,y)
 return {"n":len(x),"spearman_rho":float(s.statistic),"spearman_p":float(s.pvalue),"pearson_r":float(p.statistic),"pearson_p":float(p.pvalue)}
def resid_on(y,X):
 X=np.asarray(X,float);y=np.asarray(y,float)
 return y-X@np.linalg.lstsq(X,y,rcond=None)[0]
results={}
controls=["DUEXTTAU_area_weighted_mean","mcd19a2_dust_model_share_of_strict_pct","mod10a1f_direct_snow_positive_fraction_of_valid"]
for bias in ["all_valid_bias_noaa20_minus_snpp","strict_interior_qa0_same_lwm_bias_noaa20_minus_snpp"]:
 y=d[bias].to_numpy(float);x=d["DUANGSTR_area_weighted_mean"].to_numpy(float)
 levels=corr(y,x);diffs=corr(np.diff(y),np.diff(x))
 Xlin=np.column_stack([np.ones(len(d)),d["t"].to_numpy(float)])
 yd=resid_on(y,Xlin);xd=resid_on(x,Xlin)
 linear_detrended=corr(yd,xd)
 ya=y-pd.Series(y).groupby(d["month_of_year"]).transform("mean").to_numpy()
 xa=x-pd.Series(x).groupby(d["month_of_year"]).transform("mean").to_numpy()
 month_anomaly=corr(ya,xa)
 # Partial Spearman: rank y and x, remove time + dust loading + MCD19 dust screen + snow.
 ry=pd.Series(y).rank(method="average").to_numpy();rx=pd.Series(x).rank(method="average").to_numpy()
 C=np.column_stack([np.ones(len(d)),d["t"].to_numpy(float)]+[pd.Series(d[c]).rank(method="average").to_numpy() for c in controls])
 pr=corr(resid_on(ry,C),resid_on(rx,C))
 # year-specific checks
 by_year={}
 for yr,g in d.groupby("year"):
  by_year[str(yr)]=corr(g[bias],g["DUANGSTR_area_weighted_mean"])
 results[bias]={"levels":levels,"first_differences":diffs,"linear_detrended_residuals":linear_detrended,
  "month_of_year_anomalies":month_anomaly,"partial_spearman_controls_time_DUEXTTAU_MCD19_dust_MOD10_snow":pr,
  "by_year":by_year}
# Correlate DUANGSTR with the dust-loading and snow indicators themselves.
other={}
for v in ["DUEXTTAU_area_weighted_mean","DUEXTT25_area_weighted_mean","dust_pm25_aot_share_pct","mcd19a2_dust_model_share_of_strict_pct","mod10a1f_direct_snow_positive_fraction_of_valid"]:
 other[v]={"levels":corr(d["DUANGSTR_area_weighted_mean"],d[v]),
  "first_differences":corr(d["DUANGSTR_area_weighted_mean"].diff(),d[v].diff())}
OUT.mkdir(parents=False,exist_ok=False)
res={"status":"COMPLETED_DUANGSTR_SEASONALITY_AND_PARTIAL_ASSOCIATION_CHECK","n_months":len(d),"results_by_residual":results,"duangstr_associations":other,
 "method":["Raw monthly levels and month-to-month first differences.","Linear detrending of both variables before correlation.","Calendar-month anomalies formed by subtracting each calendar month's sample mean.","Partial Spearman by ranking the variables and residualizing against linear time, MERRA-2 DUEXTTAU, MCD19A2 dust-model share, and MOD10A1F snow-positive fraction."],
 "interpretation_limit":"Only 29 months (two complete years plus five months); month-of-year anomaly estimates use only two or three observations per calendar month. All adjusted correlations are exploratory and do not establish causal dust effects."}
(OUT/"duangstr_seasonality_control_summary.json").write_text(json.dumps(res,indent=2,ensure_ascii=False),encoding="utf-8")
rows=[]
for bias,z in results.items():
 for method,v in z.items():
  if method=="by_year":
   for yr,a in v.items():rows.append({"residual":bias,"method":"year_"+yr,**a})
  else:rows.append({"residual":bias,"method":method,**v})
pd.DataFrame(rows).to_csv(OUT/"duangstr_bias_association_checks.csv",index=False)
md=["# MERRA-2 DUANGSTR versus nighttime platform bias — confounding check","","The raw 29-month level correlation was moderate, so it was not treated as a final dust finding. The following checks test whether it survives time/season adjustment and controls for dust loading and snow.",""]
for bias,z in results.items():
 md += [f"## {bias}","| Check | n | Spearman rho | p |","|---|---:|---:|---:|"]
 for method in ["levels","first_differences","linear_detrended_residuals","month_of_year_anomalies","partial_spearman_controls_time_DUEXTTAU_MCD19_dust_MOD10_snow"]:
  a=z[method];md.append(f"| {method} | {a['n']} | {a['spearman_rho']} | {a['spearman_p']} |")
 md += ["","Year-specific raw-level correlations:"]
 for yr,a in z["by_year"].items():md.append(f"- {yr}: n={a['n']}, rho={a['spearman_rho']}, p={a['spearman_p']}")
md += ["","## DUANGSTR associations with other monthly indicators",""]
for v,z in other.items():md.append(f"- {v}: level rho={z['levels']['spearman_rho']} (p={z['levels']['spearman_p']}), first-difference rho={z['first_differences']['spearman_rho']} (p={z['first_differences']['spearman_p']}).")
md += ["","## Limitation","","This is a 29-month ecological time series. Month-of-year anomaly estimates are based on only two or three observations per calendar month. A correlation in monthly levels is not evidence that dust caused the radiance bias; the adjusted and first-difference results are the more relevant robustness checks."]
(OUT/"README.md").write_text("\n".join(md)+"\n",encoding="utf-8")
print(json.dumps(res,ensure_ascii=False))

