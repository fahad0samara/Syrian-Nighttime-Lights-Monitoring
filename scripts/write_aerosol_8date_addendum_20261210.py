import json,collections
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import spearmanr,pearsonr
R=Path(r"C:\Users\fahad\OneDrive\Desktop\Syrian Nighttime Lights Monitoring")
O=R/"outputs/new_study_2026/aerosol_8date_deepblue_darktarget_analysis_20261210"
RAW=R/"data/raw/aerosol/viirs_deepblue_darktarget_8date_20250407_20250528_20261210/acquisition_manifest.json"
platform=pd.read_csv(O/"viirs_aerosol_platform_metrics_8dates.csv")
dbdt=pd.read_csv(O/"deepblue_vs_darktarget_same_platform_8dates.csv")
cp=pd.read_csv(O/"deepblue_cross_platform_near_simultaneous_8dates.csv")
cdt=pd.read_csv(O/"darktarget_cross_platform_near_simultaneous_8dates.csv")
aer=pd.read_csv(O/"aeronet_deepblue_point_collocations_8dates.csv")
ctx=pd.read_csv(O/"aerosol_merra2_mcd19_event_context_8dates.csv")
base=json.loads((O/"aerosol_8date_analysis_summary.json").read_text(encoding="utf-8"))
manifest=json.loads(RAW.read_text(encoding="utf-8"))
v=aer[aer.valid_point_collocation==True].copy()
v["bias"]=v.deepblue_aod550-v.aeronet_aod500
v["coarse_fraction"]=v.aeronet_coarse_aod500/v.aeronet_aod500
def err(g):
 x=g.aeronet_aod500.to_numpy(float);y=g.deepblue_aod550.to_numpy(float);e=y-x
 return {"n":len(g),"bias":float(e.mean()),"mae":float(np.abs(e).mean()),"rmse":float(np.sqrt(np.mean(e**2))),
  "pearson_r":float(pearsonr(x,y).statistic) if len(g)>2 and np.std(x)>0 and np.std(y)>0 else None,
  "spearman_r":float(spearmanr(x,y).statistic) if len(g)>2 else None}
aer_stats={"all":err(v),"SNPP":err(v[v.satellite=="SNPP"]),"NOAA20":err(v[v.satellite=="NOAA20"]),
 "valid_collocations":len(v),"candidate_site_granule_pairs":len(aer),"unique_site_date":int(v[["site","date"]].drop_duplicates().shape[0]),
 "sites":v.site.value_counts().to_dict(),"dates":v.date.value_counts().sort_index().to_dict(),
 "mean_aeronet_coarse_fraction":float(v.coarse_fraction.mean()),"median_aeronet_coarse_fraction":float(v.coarse_fraction.median())}
g=v.groupby(["date","site","satellite"]).agg(db550=("deepblue_aod550","mean")).reset_index()
w=g.pivot(index=["date","site"],columns="satellite",values="db550").dropna()
e=w.NOAA20-w.SNPP
site_pair={"n_paired_site_dates":len(w),"noaa20_minus_snpp_mean":float(e.mean()) if len(e) else None,
 "noaa20_minus_snpp_median":float(e.median()) if len(e) else None,"positive_pairs":int((e>0).sum()) if len(e) else 0,
 "pairs": [{"date":idx[0],"site":idx[1],"noaa20_minus_snpp":float(val)} for idx,val in e.items()]}
cp6=cp[cp.distance_threshold_km==6].copy()
cp_summary={"dates":len(cp6),"positive_bias_dates":int((cp6.bias_b_minus_a>0).sum()),
 "mean_date_bias":float(cp6.bias_b_minus_a.mean()),"median_date_bias":float(cp6.bias_b_minus_a.median()),
 "total_paired_cells_sum_across_dates":int(cp6.n.sum()),"median_date_pearson_r":float(cp6.pearson_r.median()),
 "low_sample_dates":[{"date":x.date,"n":int(x.n)} for x in cp6.itertuples() if x.n<50],
 "date_results":cp6[["date","n","bias_b_minus_a","mae","rmse","pearson_r"]].to_dict("records")}
dt6=cdt[cdt.distance_threshold_km==6]
sd6=dbdt[dbdt.distance_threshold_km==6]
dt_summary={"date_rows":len(dt6),"min_pairs":int(dt6.n.min()),"max_pairs":int(dt6.n.max()),
 "positive_bias_dates":int((dt6.bias_b_minus_a>0).sum()),"median_date_bias":float(dt6.bias_b_minus_a.median())}
sd_summary={"platform_date_rows":len(sd6),"total_pairs":int(sd6.n.sum()),"median_pair_count":float(sd6.n.median()),
 "median_pearson_r":float(sd6.pearson_r.median()),"dt_minus_db_positive_rows":int((sd6.bias_b_minus_a>0).sum()),
 "rows":sd6[["date","satellite","n","bias_b_minus_a","pearson_r"]].to_dict("records")}
# Relation between the aerosol platform offset and independent dust indicators.
merged=cp6.merge(ctx,on="date")
def sp(x,y):
 m=np.isfinite(np.asarray(x,float))&np.isfinite(np.asarray(y,float))
 if m.sum()<3:return {"n":int(m.sum()),"rho":None,"p":None}
 z=spearmanr(np.asarray(x,float)[m],np.asarray(y,float)[m])
 return {"n":int(m.sum()),"rho":float(z.statistic) if np.isfinite(z.statistic) else None,"p":float(z.pvalue) if np.isfinite(z.pvalue) else None}
offset_dust={"cross_platform_db_bias_vs_event_DUEXTTAU":sp(merged.bias_b_minus_a,merged.event_DUEXTTAU_daily_mean),
 "cross_platform_db_bias_vs_mean_DB_dust_share":sp(merged.bias_b_minus_a,(merged.snpp_deepblue_dust_type0_share_pct+merged.noaa20_deepblue_dust_type0_share_pct)/2)}
lut={}
for x in manifest["files"]:
 k=f"{x['satellite']} {x['algorithm']}"
 lut.setdefault(k,{"product_version":set(),"l1_version":set(),"l1_lut_version":set()})
 for a in ["product_version","l1_version","l1_lut_version"]:
  lut[k][a].add(str(x["global_attributes"].get(a)))
lut={k:{a:sorted(v) for a,v in z.items()} for k,z in lut.items()}
result={"aeronet":aer_stats,"aeronet_same_site_date_cross_platform_pairs":site_pair,
 "deepblue_near_simultaneous_cross_platform_6km":cp_summary,
 "darktarget_near_simultaneous_cross_platform_6km":dt_summary,
 "deepblue_vs_darktarget_same_platform_6km":sd_summary,
 "cross_platform_aod_offset_vs_dust_indicators":offset_dust,
 "upstream_processing_versions_by_product_platform":lut,
 "merrra2_mcd19_exploratory_correlations":base["descriptive_spearman_correlations_n8"],
 "limitations":["AERONET stations are regional reference sites outside Syria; these are not in-country validation points.",
  "AERONET AOD500 and VIIRS AOD550 are compared without spectral adjustment.",
  "The 8 dates are a targeted event/control sample; correlations and nominal p-values are descriptive, not confirmatory.",
  "Cross-platform VIIRS granules are near-simultaneous but not identical in time (18-24 minutes).",
  "AERDB/AERDT product version is 2.1.0, but the upstream L1 version and LUT differ by platform.",
  "Dark Target QA3 land coverage is limited over bright surfaces; its matched pixels are not representative of all Syria.",
  "No causal attribution to nighttime radiance bias and no correction factor is supported by this sample."]}
(O/"aerosol_8date_analysis_addendum.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
md=["# Eight-date aerosol analysis — validation and platform-bias addendum","","## AERONET point checks",
 f"- {aer_stats['valid_collocations']} valid point/time collocations from {aer_stats['unique_site_date']} unique site-date combinations and {len(aer_stats['sites'])} regional stations; all stations are outside Syria.",
 f"- Overall AOD550(Deep Blue) minus AOD500(AERONET): bias {aer_stats['all']['bias']:.4f}, MAE {aer_stats['all']['mae']:.4f}, RMSE {aer_stats['all']['rmse']:.4f}, Pearson r {aer_stats['all']['pearson_r']:.3f}.",
 f"- Suomi-NPP: n={aer_stats['SNPP']['n']}, bias {aer_stats['SNPP']['bias']:.4f}, MAE {aer_stats['SNPP']['mae']:.4f}, r={aer_stats['SNPP']['pearson_r']:.3f}.",
 f"- NOAA-20: n={aer_stats['NOAA20']['n']}, bias {aer_stats['NOAA20']['bias']:.4f}, MAE {aer_stats['NOAA20']['mae']:.4f}, r={aer_stats['NOAA20']['pearson_r']:.3f}.",
 f"- Mean AERONET coarse-mode fraction at matched observations: {aer_stats['mean_aeronet_coarse_fraction']:.3f}.",
 "- Wavelengths are not harmonized (500 nm versus 550 nm); do not treat these as final validation statistics.","",
 "## Near-simultaneous platform comparison",
 f"- Across Syria, NOAA-20 Deep Blue AOD was higher in {cp_summary['positive_bias_dates']}/{cp_summary['dates']} dates; median date-level paired bias was {cp_summary['median_date_bias']:+.4f}, mean {cp_summary['mean_date_bias']:+.4f}.",
 f"- The 6-km spatial match yielded {cp_summary['total_paired_cells_sum_across_dates']:,} paired cells summed over dates; the 14-pair date is flagged as low sample.",
 f"- At the 9 AERONET site-date pairs where both platforms had valid collocations, NOAA-20 minus SNPP averaged {site_pair['noaa20_minus_snpp_mean']:+.4f}, median {site_pair['noaa20_minus_snpp_median']:+.4f}; only {site_pair['positive_pairs']}/9 were positive. These stations are outside Syria, so this is not inconsistent with a different Syria-wide spatial pattern.",
 f"- Dark Target cross-platform results were mixed ({dt_summary['positive_bias_dates']}/{dt_summary['date_rows']} positive dates); land QA3 coverage remains limited.",
 f"- Deep Blue versus Dark Target same-platform matched-cell correlations varied substantially (median r={sd_summary['median_pearson_r']:.3f}); the algorithms should not be treated as interchangeable.","",
 "## Processing-version confounder",
 "| Product/platform | Product version | Upstream L1 version | L1 LUT version(s) |","|---|---|---|---|"]
for k,z in lut.items():md.append(f"| {k} | {', '.join(z['product_version'])} | {', '.join(z['l1_version'])} | {', '.join(z['l1_lut_version'])} |")
md += ["","## Dust versus platform offset",
 f"- Deep Blue dust-type share tracked MERRA-2 event-day DUEXTTAU in this selected sample (Spearman rho={base['descriptive_spearman_correlations_n8']['event_DUEXTTAU_daily_mean']['spearman_r']:.3f}, n=8) and the MCD19A2 8-day dust screen (rho={base['descriptive_spearman_correlations_n8']['mcd19_8day_dust_best_share_pct']['spearman_r']:.3f}, n=8).",
 f"- The cross-platform Deep Blue AOD offset itself did not track event-day DUEXTTAU (rho={offset_dust['cross_platform_db_bias_vs_event_DUEXTTAU']['rho']:.3f}) or mean Deep Blue dust share (rho={offset_dust['cross_platform_db_bias_vs_mean_DB_dust_share']['rho']:.3f}).",
 "- These are descriptive associations from eight selected dates. They do not prove that dust causes the platform AOD difference, and they do not establish a cause for the nighttime radiance residual.","",
 "## Decision",
 "The selected dates confirm that dust episodes are present and that Deep Blue and MERRA-2 show coherent event-level variation. However, the near-simultaneous Deep Blue cross-platform AOD offset is not explained by dust intensity in this sample. Different upstream L1 versions/LUTs are a material confounder. AERONET checks are regional and wavelength-mismatched. Do not apply a correction factor or attribute the nighttime radiance bias to dust from these results."]
(O/"README_ADDENDUM.md").write_text("\n".join(md)+"\n",encoding="utf-8")
print(json.dumps({"aeronet":aer_stats,"site_pairs":site_pair,"cross_platform":cp_summary,"darktarget":dt_summary,"dbdt":sd_summary,"offset_dust":offset_dust,"versions":lut},ensure_ascii=False))

