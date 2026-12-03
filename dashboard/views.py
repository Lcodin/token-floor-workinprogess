from dataclasses import asdict
import json
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from charts import equilibrium,plot,MINT,BLUE,AMBER
from token_floor.audit import comparison_summary,select_comparisons
from token_floor.structural import REGISTRY,compare,evaluate,cost_sweep
from token_floor.households import subscription

def fmt(value,prefix="",dec=2):
    return "Unavailable" if value is None else f"{prefix}{value:,.{dec}f}"

def cards(items):
    for col,(label,value) in zip(st.columns(len(items)),items):
        col.metric(label,value)

def overview(r,cfg,p):
    st.markdown("**When can inference become an affordable, interchangeable utility?**")
    st.caption("M1 historical gate · Inconclusive    /    M1.2 · Audit revised    /    M2 · Conditional structural benchmark")
    cards([("Sustainable cost",fmt(r["sustainable"],"$")),("Equilibrium price",fmt(r["equilibrium"],"$")),
           ("Scarcity premium",fmt(r["premium"],"$")),("Market regime",r["regime"])])
    st.caption(f"ESTIMATED · USD per basket of one million generated tokens with {p.context:,} input per {p.generated:,} output tokens.")
    left,right=st.columns([2,1])
    with left:
        st.subheader("Market equilibrium")
        equilibrium(r,cfg)
    with right:
        st.subheader("Capacity & access")
        st.metric("Effective capacity / period",fmt(r["capacity"],dec=0))
        st.metric("Monthly API bill",fmt(r["indicators"]["monthly_api_bill"],"$"))
        st.write("Within budget" if r["indicators"]["affordable"] else "Above budget")
        st.write("Substitutability assumed" if r["indicators"]["substitutable"] else "Interchangeability unestablished")
    st.info("Private fleet costs, latent demand and binding physical scarcity remain unidentified. The curves describe the selected assumptions.")

def history(root):
    source=st.radio("Evidence series",["M1.1 provider tariff records","M1 original DeepSeek V3"],horizontal=True)
    if source.startswith("M1.1"):
        df=pd.read_csv(root/"data/processed/m1_1/api_tariffs.csv")
        keys=["input","output","cache_read","write_5m","write_1h","combined"]
    else:
        df=pd.read_csv(root/"data/processed/panel.csv").rename(columns={"input_usd_m":"input","output_usd_m":"output","cache_hit_usd_m":"cache_read"})
        df=df.assign(provider="DeepSeek",model_or_tier="Original V3",service="standard",
                     event=df["date"].map(lambda d:"launch promotion" if d<"2025-02-08" else "post-promotion"))
        keys=["input","output","cache_read"]
    a,b,c=st.columns(3)
    provider=a.selectbox("Provider",sorted(df.provider.unique()))
    df=df[df.provider==provider]
    model=b.selectbox("Model or tier",sorted(df.model_or_tier.unique()))
    df=df[df.model_or_tier==model]
    services=c.multiselect("Billing tier",sorted(df.service.unique()),default=sorted(df.service.unique()))
    df=df[df.service.isin(services)]
    keys=st.multiselect("Token classes",[k for k in keys if df[k].notna().any()],default=[k for k in keys if df[k].notna().any()])
    if df.empty or not keys:
        st.info("Select a billing tier and token class to display observations.")
        return
    cards([("Tariff records",str(len(df))),("First observation",df.date.min()),("Last observation",df.date.max())])
    fig=go.Figure()
    for k in keys:
        for tier,sub in df.dropna(subset=[k]).groupby("service"):
            fig.add_scatter(x=sub.date,y=sub[k],name=f"{k} · {tier}",mode="markers",marker=dict(size=10),
                            text=sub.event,hovertemplate="%{x}<br>$%{y} / 1M<br>%{text}<extra>%{fullData.name}</extra>")
    plot(fig,"Evidence date","Nominal USD / million tokens")
    st.caption("OBSERVED · Dots mark dated records. Repeated catalogue prices and launch announcements have distinct date roles.")
    columns=[k for k in ["date","date_role","service","event","context",*keys,"url"] if k in df]
    st.dataframe(df[columns],hide_index=True,column_config={"url":st.column_config.LinkColumn("Primary source")})

def laboratory(r,cfg,p,shock,slo,rows):
    st.caption(f"Scenario profile · {p.hardware.upper()} / {p.gpus} GPUs / {p.precision.upper()} / concurrency {p.concurrency} · {cfg['basis']} basis")
    cards([("Sustainable / basket",fmt(r["sustainable"],"$")),("Short-run marginal / basket",fmt(r["marginal"],"$")),
           ("Service requirement","Eligible" if r["eligible"] else "Outside SLO")])
    a,b=st.columns(2)
    with a:
        st.subheader("Cost components")
        if r["costs"]:
            fig=go.Figure(go.Bar(x=list(r["costs"].values()),y=list(r["costs"]),orientation="h",marker_color=MINT))
            plot(fig,"USD / basket","",245)
        else: st.info("No eligible cost under these service conditions.")
    with b:
        st.subheader("Planned load sensitivity")
        sweep=pd.DataFrame(cost_sweep(p,cfg,shock,slo))
        plot(go.Figure(go.Scatter(x=sweep["Planned load"],y=sweep["USD per basket"],mode="lines+markers",line_color=BLUE)),
             "Active share of available time","USD / basket",245)
    st.subheader("GPT OSS 120B · audited rental comparison")
    strict=comparison_summary(select_comparisons(rows,.25,10))
    free=comparison_summary(rows)
    selected=select_comparisons(rows,*slo)
    current=comparison_summary(selected)
    cards([("Bill at observed Bedrock rates",fmt(rows[0]["api_usd_m_output_equal_mix"],"$")),
           ("Unscreened minimum",fmt(free["min_cost"],"$")),("Strict minimum",fmt(strict["min_cost"],"$")),
           ("Current SLO minimum",fmt(current["min_cost"],"$"))])
    st.caption(f"Strict screen · p99 first token ≤0.25 s and completion ≤10 s. Current screen retains {current['count']} of {free['count']} configurations. Each bill covers 1M input + 1M output tokens.")
    if selected:
        fig=go.Figure()
        for hw in ("h100","h200"):
            sub=[x for x in selected if x["hardware"]==hw]
            fig.add_scatter(x=[x["concurrency"] for x in sub],y=[x["usd_m_output_at_full_load"] for x in sub],
                            mode="markers",name=hw.upper(),marker=dict(opacity=.45,size=6))
        fig.add_hline(y=rows[0]["api_usd_m_output_equal_mix"],line_dash="dot",annotation_text="Bedrock tariff")
        plot(fig,"Maximum concurrency","Rental USD / nominal basket",290)
    st.caption("The eight-way reference transfers benchmark throughput to an Oregon retail rental. Provider production cost, production quality and paid procurement rates are unknown.")

def market(r,cfg):
    cards([("Inverse demand at capacity",fmt(r["clearing"],"$")),("Equilibrium",fmt(r["equilibrium"],"$")),
           ("Scarcity rent / basket",fmt(r["premium"],"$")),("Regime",r["regime"])])
    equilibrium(r,cfg)
    cards([("Served baskets",fmt(r["served"],dec=0)),("Spare capacity",fmt(r["spare"],dec=0)),
           ("Capacity utilization","—" if r["utilization"] is None else f"{r['utilization']:.1%}")])
    st.subheader("Commercial allocation")
    st.write(f"At the assumed posted price of {fmt(r['posted'],'$')}, desired workload is {fmt(r['commercial_demand'],dec=0)} baskets; "
             f"{fmt(r['commercial_served'],dec=0)} are served and {fmt(r['rationed'],dec=0)} are rationed.")
    st.caption("The commercial allocation uses its own price, discount and differentiation assumptions. Structural rent applies only to the competitive benchmark.")

def geopolitics(r,cfg,p,slo,preset):
    scenarios=compare(p,cfg,slo)
    scenarios["Active · "+preset]=r
    df=pd.DataFrame({name:{k:s[k] for k in ("sustainable","capacity","equilibrium","premium","regime")} for name,s in scenarios.items()}).T
    st.subheader("Scenario comparison")
    for key in ('sustainable','capacity','equilibrium','premium'):
        df[key]=pd.to_numeric(df[key])
    st.dataframe(df, width="stretch")
    base=scenarios["Base case"]
    a,b=st.columns(2)
    with a:
        st.subheader("Unit cost channel")
        plot(go.Figure(go.Bar(y=["Base","Active"],x=[base["sustainable"],r["sustainable"]],orientation="h",marker_color=[BLUE,MINT])),
             "USD / basket","",210)
        st.caption("Duty reaches owned acquisition expense or rentals via explicit pass-through. Energy prices enter owned electricity only. Compliance adds a variable charge.")
    with b:
        st.subheader("Quantity channel")
        plot(go.Figure(go.Bar(y=["Base","Active"],x=[base["capacity"],r["capacity"]],orientation="h",marker_color=[BLUE,AMBER])),
             "Serviceable baskets / period","",210)
        st.caption("Export limits and supply disruption reduce accessible nodes. Power availability limits service hours. Grid delay affects commissioning of pipeline nodes.")

def commodity(r,cfg):
    facts=r["indicators"]
    cards([("Cost proximity","Unavailable" if facts["close"] is None else ("Inside band" if facts["close"] else "Outside band")),
           ("Budget test","Affordable" if facts["affordable"] else "Above budget"),
           ("Substitutability","Assumed" if facts["substitutable"] else "Unestablished"),
           ("Service equivalence","Assumed" if facts["service_equivalent"] else "Unestablished")])
    st.subheader("Subscription break-even")
    tiers=sorted({5.,10.,20.,cfg["monthly_budget"]})
    data=[subscription(f,cfg["usage_low"],cfg["usage_high"],cfg["heavy_share"],cfg["subscription_overhead"],
                       cfg["target_margin"],facts["cost_per_total"]) for f in tiers]
    frame=pd.DataFrame(data)
    plot(go.Figure(go.Bar(x=[f"${x:g}" for x in tiers],y=frame.max_cost,marker_color=MINT)),
         "Monthly subscription","Maximum USD / million total tokens",270)
    st.dataframe(frame.rename(columns={"fee":"USD/month","usage":"Expected M total tokens","max_cost":"Maximum USD/M tokens","spend":"Estimated cost/user","required_fee":"Required fee"}),hide_index=True)
    st.caption("Usage is an assumed two-point monthly distribution. A negative cost allowance means overhead alone exceeds the target. An affordable plan still requires comparable task quality and substitutable service to support a commodity interpretation.")

def methods(root,cfg,shock,p,slo,overrides):
    tabs=st.tabs(["Model","Parameter registry","Source manifest","Reports & decisions"])
    with tabs[0]:
        st.markdown((root/"reports/M2_structural_model.md").read_text(encoding="utf-8"))
    with tabs[1]:
        table=[{"Parameter":k,"Class":"ASSUMED","Value":v,"Unit":unit,"Interpretation":desc}
               for group,values in (("settings",cfg),("shocks",shock)) for k,(_,__,unit,desc) in REGISTRY[group].items() for v in [values[k]]]
        for key in ("profile_id", "basis", "quality_verified"):
            table.append({"Parameter":key,"Class":"ASSUMED","Value":cfg[key],"Interpretation":"Scenario selection"})
        for key,value in zip(("p99 first token limit","p99 completion limit"),slo):
            table.append({"Parameter":key,"Class":"ASSUMED","Value":value,"Unit":"seconds"})
        for key,value in asdict(p).items():
            if value is not None:
                table.append({"Parameter":key,"Class":"ASSUMED" if key in overrides else "OBSERVED","Value":value,
                              "Interpretation":"Custom benchmark assumption" if key in overrides else "Producer measurement / configuration"})
        frame=pd.DataFrame(table)
        frame["Value"]=frame["Value"].astype(str)
        st.dataframe(frame,hide_index=True)
        st.caption("OBSERVED · originally selected benchmark fields. Custom overrides and transfer to the simulated host are ASSUMED. Engine results are ESTIMATED.")
    with tabs[2]:
        data=json.loads((root/"data/processed/m1_1/source_manifest.json").read_text())
        data.extend(json.loads(f.read_text()) for f in sorted((root/"data/raw").glob("m1_2-retrieval-*.json")))
        st.dataframe(pd.DataFrame(data)[["key","status","retrieved","sha256","url"]],hide_index=True,column_config={"url":st.column_config.LinkColumn("Source")})
    with tabs[3]:
        files=sorted((root/"reports").glob("*.md"))+[root/n for n in ("AGENTS.md","DECISIONS.md","DATA_GAPS.md","METHODOLOGY.md")]
        doc=st.selectbox("Research document",files,format_func=lambda x:x.name)
        st.markdown(doc.read_text(encoding="utf-8"))
