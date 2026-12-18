"""Visualize the archived independent numerical check; do not rerun or alter it."""
from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
def main():
    d=json.loads((ROOT/"docs/verification/evidence/2026-12-14-local/full/independent-check.json").read_text())
    c={r["id"]:r["observed"] for r in d["checks"]}
    horizons=c["blocks.acceptances_by_horizon"]
    fig,ax=plt.subplots(1,2,figsize=(11.8,5.0),layout="constrained")
    plt.rcParams.update({"font.size":11})
    a,b=ax
    a.barh(["Reference cases","Early certificates"],[c["interval_box.reference_total"],c["interval_box.early_total"]],color=["#7b9bad","#087e7e"])
    a.set_xscale("log");a.set_xlim(1e4,5e5);a.set_title("Interval-box audit");a.set_xlabel("Count (log scale)");a.invert_yaxis()
    for i,v in enumerate([c["interval_box.reference_total"],c["interval_box.early_total"]]):a.text(v*1.03,i,f"{v:,}",va="center")
    counts=[horizons[k] for k in sorted(horizons,key=int)]
    b.bar(sorted(horizons,key=int),counts,color="#087e7e",width=.58);b.set_ylim(0,2100);b.set_title("Directional block acceptances");b.set(xlabel="Prediction horizon N",ylabel="Accepted queries")
    for i,v in enumerate(counts):b.text(i,v+45,f"{v:,}",ha="center")
    for x in ax:x.spines[["top","right"]].set_visible(False);x.grid(axis="x" if x is a else "y",alpha=.18);x.set_axisbelow(True)
    fig.suptitle(f"Directional MPC · {d['counts']['pass']} checks passed, {d['counts']['fail']} failed",fontsize=19,fontweight="bold",color="#142d42")
    fig.get_layout_engine().set(rect=(0,.06,1,.94))
    fig.text(.5,.018,f"Archived 14 Dec 2026 numerical audit · wrong accepted block decisions: {c['blocks.wrong_accepted']} · hardware: not run",ha="center",fontsize=10,color="#566979")
    out=ROOT/"docs/images/numerical-audit.png";out.parent.mkdir(parents=True,exist_ok=True);fig.savefig(out,dpi=150,bbox_inches="tight")
if __name__=="__main__":main()
