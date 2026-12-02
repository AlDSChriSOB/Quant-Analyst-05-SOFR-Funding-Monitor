from argparse import ArgumentParser
from calendar import monthrange
from collections import Counter,deque
from csv import DictWriter
from datetime import date
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from statistics import median
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parent
START,END="2018-04-03","2026-10-31"
API="https://markets.newyorkfed.org/api/rates"
URLS={n:f"{API}/{p}/search.json?startDate={START}&endDate={END}&type=rate" for n,p in {"SOFR":"secured/sofr","EFFR":"unsecured/effr"}.items()}
TERMS="https://www.newyorkfed.org/privacy/termsofuse.html"
WINDOW=60

def load_raw(url,file):
    if file is not None:return file.read_bytes()
    with urlopen(url,timeout=60) as f:return f.read()
def parse(raw,typ):
    rows={}
    for r in json.loads(raw)["refRates"]:
        d=date.fromisoformat(r["effectiveDate"])
        if r["type"]!=typ or d in rows or not START<=d.isoformat()<=END:raise ValueError("Unexpected rates, duplicate or outside requested period")
        x=r["percentRate"]
        if not isinstance(x,(float,int)) or not 0<=x<=30:raise ValueError("Missing or invalid rate")
        iqr=None
        if typ=="SOFR" and all(isinstance(r.get(k),(float,int)) for k in ("percentPercentile25","percentPercentile75")):
            iqr=round(100*(r["percentPercentile75"]-r["percentPercentile25"]),4)
            if iqr<0:raise ValueError("Negative dispersion")
        rows[d]=(x,iqr)
    if not rows:raise ValueError("Empty history")
    return rows
def band(history,min_delta):
    center=median(history)
    scale=1.4826*median(abs(x-center) for x in history)
    return center,max(min_delta,5*scale)
def analyse(sofr,effr,window=WINDOW):
    common=sorted(sofr.keys() & effr.keys())
    spreads=deque(maxlen=window);iqrs=deque(maxlen=window)
    alerts=[]; tested=0; dispersion_tested=0; missing_iqr=0; counts=Counter()
    for day in common:
        s,iqr=sofr[day]
        spread=round((s-effr[day][0])*100,4)
        flags=[]
        if len(spreads)==window:
            tested+=1
            ctr,limit=band(spreads,12)
            if abs(spread-ctr)>=limit:flags.append("spread")
        else: ctr=limit=None
        if iqr is not None and len(iqrs)==window:
            dispersion_tested+=1
            ict,ilimit=band(iqrs,10)
            if iqr-ict>=ilimit:flags.append("dispersion")
        else: ict=ilimit=None
        if flags:
            near_end=monthrange(day.year,day.month)[1]-day.day<=3
            counts.update(flags)
            alerts.append(dict(effective_date=day.isoformat(),flags="+".join(flags),spread_bp=spread,
               spread_prior_median_bp=ctr,spread_alert_distance_bp=round(limit,4) if limit is not None else None,
               repo_iqr_bp=iqr,iqr_prior_median_bp=ict,iqr_distance_bp=round(ilimit,4) if ilimit is not None else None,
               within_three_calendar_days_of_month_end=near_end))
        spreads.append(spread)
        if iqr is not None:iqrs.append(iqr)
        else:missing_iqr+=1
    return {"matched_dates":len(common),"unmatched_sofr_dates":len(sofr)-len(common),"unmatched_effr_dates":len(effr)-len(common),
            "spread_tested_dates":tested,"dispersion_tested_dates":dispersion_tested,"missing_dispersion_dates":missing_iqr,
            "alert_days":len(alerts),"alert_counts":dict(counts),"alerts":alerts}
def render(r):
    alerts=r["alerts"]
    strongest=sorted(alerts,key=lambda x:abs(x["spread_bp"]-(x["spread_prior_median_bp"] or 0)),reverse=True)[:12]
    records="".join(f'<tr><td>{x["effective_date"]}</td><td>{x["flags"]}</td><td>{x["spread_bp"]:+.0f}</td><td>{x["repo_iqr_bp"] if x["repo_iqr_bp"] is not None else "—"}</td><td>{"Yes" if x["within_three_calendar_days_of_month_end"] else "No"}</td></tr>' for x in strongest)
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Funding and collateral monitor</title><style>
body{{background:#eff5f1;color:#182f27;font:16px system-ui;margin:0}}main{{max-width:1000px;margin:auto;padding:21px}}section{{background:white;border-radius:14px;padding:18px;margin:16px 0}}table{{border-collapse:collapse;min-width:560px}}td,th{{border-bottom:1px solid #d9e6dd;padding:8px;text-align:left}}.scroll{{overflow:auto}}</style><main><a href="README.md">Project methods</a><h1>Funding and collateral monitor</h1><p>New York Fed SOFR and EFFR · {START} to {END} · historical diagnostics only</p>
<section><h2>{r["alert_days"]} review dates</h2><p>{r["matched_dates"]:,} matched effective dates; {r["spread_tested_dates"]:,} dates with 60 prior matched rates. {r["alert_counts"].get("spread",0)} spread alerts and {r["alert_counts"].get("dispersion",0)} dispersion alerts; flags can overlap.</p><p>A positive spread means more expensive Treasury repo funding by this benchmark comparison. It does not indicate the value or availability of your collateral.</p></section>
<section class=scroll><h2>Largest spread deviations among flagged dates</h2><table><thead><tr><th>Effective date</th><th>Rule</th><th>SOFR − EFFR (bp)</th><th>SOFR IQR (bp)</th><th>Near month-end</th></tr></thead><tbody>{records}</tbody></table></section>
<section><h2>Review workflow</h2><ol><li>Check the effective date and vintage against the New York Fed.</li><li>Separate spread alerts from transaction-rate dispersion and check calendar effects.</li><li>Use funding desk exposure, collateral and limit data before any escalation. This monitor has none of those internal inputs.</li></ol><p><a href="alerts.csv">All derived alerts</a> · <a href="report.json">Run provenance</a> · <a href="{TERMS}">New York Fed terms</a></p></section></main></html>"""
def main():
    a=ArgumentParser();a.add_argument("--cache",type=Path);arg=a.parse_args()
    raw={n:load_raw(u,arg.cache/f"{n.lower()}.json" if arg.cache else None) for n,u in URLS.items()}
    data={n:parse(b,n) for n,b in raw.items()};r=analyse(data["SOFR"],data["EFFR"])
    r["sources"]={n:{"url":URLS[n],"sha256":sha256(b).hexdigest(),"raw_rate_count":len(data[n]),"terms":TERMS} for n,b in raw.items()}
    r["window_effective_days"]=WINDOW
    (ROOT/"report.json").write_text(json.dumps(r,indent=2)+"\n",encoding="utf-8")
    (ROOT/"index.html").write_text(render(r),encoding="utf-8")
    with (ROOT/"alerts.csv").open("w",encoding="utf-8",newline="") as f:
        w=DictWriter(f,list(r["alerts"][0]));w.writeheader();w.writerows(r["alerts"])
if __name__=="__main__":main()
