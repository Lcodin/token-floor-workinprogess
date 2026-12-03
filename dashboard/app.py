from dataclasses import replace
from pathlib import Path
import sys
import pandas as pd
import streamlit as st

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"dashboard")]
from token_floor.audit import load_comparisons
from token_floor.structural import BASE,PRESETS,ZERO,REGISTRY,evaluate,profile_from_row
import consumer_views
from views import overview,history,laboratory,market,geopolitics,commodity,methods

st.set_page_config(page_title="Token Floor · Research terminal",page_icon="◈",layout="wide")
st.markdown("""<style>
.block-container{max-width:1450px;padding-top:2.1rem;padding-bottom:3rem}
[data-testid="stSidebar"]{background:#101720;border-right:1px solid #263341}
[data-testid="stMetric"]{background:#141e29;border:1px solid #293948;border-radius:6px;padding:13px 15px}
[data-testid="stMetricValue"]{font-variant-numeric:tabular-nums;letter-spacing:-.04em}
h1,h2,h3{letter-spacing:-.035em} h1{font-size:2.2rem}
.terminal-name{font:700 1.5rem sans-serif;letter-spacing:-.05em;color:#e7f2ef}
.terminal-name span{color:#55d9bc} div[data-testid="stCaptionContainer"]{color:#a1b4c5}
</style>""",unsafe_allow_html=True)

@st.cache_data
def evidence():
    return load_comparisons()

rows=evidence()
ss=st.session_state
ss.setdefault("cfg",BASE.copy())
ss.setdefault("limits",(1.,10.))
ss.setdefault("active_preset","Base case")
ss.shock={**ZERO,**ss.get("shock",{})}
ss.setdefault("custom_profile",{})
cfg=ss.cfg
pages=["Overview","Historical API pricing","Inference cost laboratory","Supply, demand & equilibrium",
       "Geopolitical scenarios","The road to commodity AI","Research & methodology","Consumer subscription history","Subscription feasibility laboratory",
       "Event simulator 2026–2036"]

with st.sidebar:
    st.markdown('<div class="terminal-name">◈ <span>Token</span> Floor</div>',unsafe_allow_html=True)
    st.caption("Inference economics · Local research terminal")
    page=st.radio("Workspace",pages,key="navigation",label_visibility="collapsed")
    st.divider()
    preset=st.selectbox("Active scenario",list(PRESETS),index=list(PRESETS).index(ss.active_preset))
    if preset!=ss.active_preset:
        ss.active_preset=preset
        ss.shock={**ZERO,**PRESETS[preset]}
        for k in ZERO:
            ss.pop("shock_widget_"+k,None)
    st.caption("ASSUMED · Deterministic scenario")
    if st.button("Reset assumptions"):
        for key in list(ss):
            if key!="navigation":
                del ss[key]
        st.rerun()

def controls(names,section="settings"):
    values=cfg if section=="settings" else ss.shock
    cols=st.columns(3)
    for i,name in enumerate(names):
        lo,hi,unit,meaning=REGISTRY[section][name]
        integer=name in ("installed_gpus","pipeline_nodes","alternatives","gpus_per_node")
        typ=int if integer else float
        with cols[i%3]:
            values[name]=st.number_input(name.replace("_"," ").capitalize(),typ(lo),typ(hi),typ(values[name]),
                key=("setting_" if section=="settings" else "shock_widget_")+name,
                step=1 if integer else (1000. if name=="demand_m" else .01),
                help=f"ASSUMED · {unit}. {meaning}")

st.title("TOKEN-FLOOR — What will intelligence cost in 2036?" if page == "Overview" else page)
if page==pages[2]:
    with st.expander("Serving profile and service-level requirements",expanded=False):
        options={r["id"]:r for r in rows}
        pid=st.selectbox("Observed benchmark configuration",list(options),index=list(options).index(cfg["profile_id"]),
                         format_func=lambda k:f"{k} · {options[k]['hardware'].upper()} · {options[k]['framework']} · concurrency {options[k]['concurrency']}")
        if cfg["profile_id"]!=pid:
            cfg["profile_id"]=pid
            cfg["rental_usd_gpu_hour"]=options[pid]["usd_gpu_h"]
            ss.pop("setting_rental_usd_gpu_hour",None)
            ss.custom_profile={}
        a,b=st.columns(2)
        ss.limits=(a.number_input("Maximum p99 first-token time (s)",.001,10000.,ss.limits[0],format="%.3f"),
                   b.number_input("Maximum p99 completion time (s)",.001,10000.,ss.limits[1],format="%.3f"))
        custom=st.toggle("Use assumed throughput and workload shape",value=bool(ss.custom_profile))
        if custom:
            old=ss.custom_profile
            row=options[pid]
            overrides={}
            for i,(name,label,default) in enumerate([("context","Input tokens",1024),("generated","Output tokens",1024),
                ("concurrency","Concurrent requests",row["concurrency"]),("batch_limit","Batch token limit",8192),
                ("output_tps","Output tokens/s/GPU",row["output_tps_gpu"]),("input_tps","Input tokens/s/GPU ceiling",row["output_tps_gpu"]),
                ("ttft","Assumed p99 TTFT (s)",row["p99_ttft_s"]),("e2e","Assumed p99 E2E (s)",row["p99_e2e_s"])]):
                val=old.get(name,default)
                overrides[name]=[a,b][i%2].number_input(label,min_value=1 if isinstance(default,int) else .0001,value=val,key="custom_"+name)
            ss.custom_profile=overrides
            st.caption("ASSUMED · Enter joint rates and latency for this configuration. Changing context or batching requires new performance assumptions.")
        else:
            ss.custom_profile={}
    with st.expander("Infrastructure and operating assumptions"):
        cfg["basis"]=st.radio("Accounting basis",["Rental","Owned"],index=int(cfg["basis"]=="Owned"),horizontal=True)
        controls(["planned_load","serving_efficiency","variable_usd_m"]+
                 (["rental_usd_gpu_hour"] if cfg["basis"]=="Rental" else ["gpu_purchase_usd","host_cost_gpu","life_years","capital_rate","residual_fraction","facility_usd_gpu_hour","active_kw","idle_kw","pue","energy_usd_kwh"]))
elif page==pages[3]:
    with st.expander("Market and infrastructure assumptions",expanded=True):
        controls(["installed_gpus","inference_share","hardware_availability","power_share","pipeline_nodes","delay_days",
                  "demand_m","growth","elasticity","anchor_price","intensity","rebound","serving_efficiency","variable_usd_m",
                  "commercial_price","markup","subsidy","differentiation"])
elif page==pages[4]:
    with st.expander("Customize active shock",expanded=False):
        controls(list(ZERO),"shocks")
elif page==pages[5]:
    with st.expander("Household and provider assumptions",expanded=False):
        controls(["monthly_budget","usage_low","usage_high","heavy_share","target_margin","subscription_overhead","alternatives","cost_band"])
        cfg["quality_verified"]=st.checkbox("Assume equivalent task quality and commercial SLOs",value=cfg["quality_verified"])

profile=profile_from_row(next(r for r in rows if r["id"]==cfg["profile_id"]))
profile=replace(profile,**ss.custom_profile)
try:
    result=evaluate(profile,cfg,ss.shock,ss.limits)
    if page==pages[0]: overview(result,cfg,profile)
    elif page==pages[1]: history(ROOT)
    elif page==pages[2]: laboratory(result,cfg,profile,ss.shock,ss.limits,rows)
    elif page==pages[3]: market(result,cfg)
    elif page==pages[4]: geopolitics(result,cfg,profile,ss.limits,preset)
    elif page==pages[5]: commodity(result,cfg)
    elif page==pages[7]: consumer_views.history()
    elif page==pages[8]: consumer_views.laboratory(result,cfg)
    elif page==pages[9]: consumer_views.simulator(cfg,profile,ss.limits)
    else: methods(ROOT,cfg,ss.shock,profile,ss.limits,ss.custom_profile)
except ValueError as exc:
    st.error(str(exc))
