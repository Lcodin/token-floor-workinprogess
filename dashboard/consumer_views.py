import csv
import json

import altair as alt
import pandas as pd
import streamlit as st

from token_floor.consumer_history import PANEL, access_price, bundle, read_panel
from token_floor.households import REGIMES, Supply, Workload, affordability, commercial, thresholds


def _csv(name):
    with (PANEL / (name + ".csv")).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def history():
    rows = read_panel()
    metrics = json.loads((PANEL / "metrics.json").read_text(encoding="utf-8"))
    region = st.selectbox("Evidence market", ["USD reference", "US", "ES"])
    currency = "EUR" if region == "ES" else "USD"
    st.caption("OBSERVED · Dated offers from official pages, announcements and Wayback snapshots of official pages. "
               "USD reference pages do not establish US checkout terms. Anthropic pages state prices exclude tax; "
               "other tax treatment is unstated. ES is a separate EUR series, never converted.")
    subset = [r for r in rows if r["region"] == region]
    prices = pd.DataFrame([r for r in subset if r["price"] is not None])
    prices["date"] = pd.to_datetime(prices["date"])
    prices["provider"] = prices["plan_id"].str.split("/").str[0]
    chart = alt.Chart(prices).mark_circle(size=85).encode(
        x=alt.X("date:T", title="Observation date", axis=alt.Axis(format="%b %Y")),
        y=alt.Y("price:Q", title=f"Monthly list price ({currency}, log scale)", scale=alt.Scale(type="log")),
        color=alt.Color("provider:N", title="Provider"),
        shape=alt.Shape("price_basis:N", title="Price basis"),
        tooltip=["date:T", "plan_id:N", "price:Q", "price_basis:N", "tax:N"])
    st.altair_chart(chart, width="stretch")
    st.caption("Each point is one dated observation. Points do not imply uninterrupted prices between dates. "
               "'from' marks a displayed starting price for a plan family.")

    st.subheader("Witnessed price points by provider and year")
    ladder = [dict(Provider=k.split("|")[0], Market=k.split("|")[1], Currency=k.split("|")[2], Year=k.split("|")[3],
                   **{"Price points": ", ".join(f"{p:g}" for p in v)})
              for k, v in metrics["Witnessed price ladder by provider, market and year"].items()]
    st.dataframe(pd.DataFrame(ladder), hide_index=True)
    st.caption("Distinct list prices seen in that year's sources only. A missing price point is unobserved, not absent.")

    st.subheader("Capability and allowance changes")
    show = st.checkbox("Only show bundles priced at exactly 20 on the observation date")
    shown = bundle(rows, 20, currency, region) if show else subset
    details = [{"Date": r["date"], "Plan": r["plan_id"], currency: r["price"], "Access": a.get("capability"),
                "Allowance": a.get("allowance"), "Quantity": a.get("amount"), "Unit": a.get("unit"),
                "Reset": a.get("reset"), "Service": a.get("service"), "Ads": r["ads"], "Credits": r["additional_credits"],
                "Notes": r["notes"], "Evidence": r["evidence"], "Source": r["url"], "Archive": r["archive_url"]}
               for r in shown for a in r["access"] or [{}]]
    st.dataframe(pd.DataFrame(details), hide_index=True,
                 column_config={"Source": st.column_config.LinkColumn(), "Archive": st.column_config.LinkColumn()})
    st.caption("Allowance status: documented unlimited / dynamic / undisclosed / numerical / relative / missing. "
               "Missing is not unlimited. Blank fields are unobserved.")

    st.subheader("Capability-fixed access")
    hours = st.number_input("Required GPT-Live-1 voice hours per day", 1, 24, 10)
    fee = access_price(rows, "2026-09-09", "USD reference", "USD", "GPT-Live-1", "hours", "day", hours, "voice")
    st.metric("Lowest documented fee among jointly priced offers", f"${fee:.0f}/month" if fee is not None else "Unknown")
    st.caption("USD reference · 9 September 2026 · Voice mode, no latency guarantee. Plus allowed 3 hours but its price "
               "was not restated on that date. This is the only capability with numeric allowances on several priced "
               "tiers on one date; no capability-fixed price series over time is defensible yet.")

    st.subheader("Chronological list-price baselines")
    base = metrics["Chronological list-price baselines"]
    a, b, c = st.columns(3)
    a.metric("Prior-only targets", base["n_targets"], help=f"{base['n_series_with_targets']} plan/market series")
    b.metric("Constant nominal MAE", f"{base['constant_mae']:.2f}")
    c.metric("Log-trend MAE", "n/a" if base["trend_mae"] is None else f"{base['trend_mae']:.2f}",
             help=f"{base['n_trend_targets']} targets with two earlier dates")
    st.dataframe(pd.DataFrame(base["targets"]), hide_index=True)
    st.caption("No witnessed nominal list-price change occurred inside any plan series, so both baselines are exact "
               "in-sample of this sparse panel. This describes sticky sticker prices; it is not evidence that prices "
               "will stay flat through 2036. Diffusion-lag and capability-fixed baselines are not evaluable "
               "(one uncensored lag; one priced date).")

    st.subheader("Diffusion of identical named features")
    diff = [dict(Case=k, **v) for k, v in metrics.items() if k.startswith(("Deep research", "Astra"))]
    st.dataframe(pd.DataFrame(diff), hide_index=True)
    st.caption("Censored = not yet observed on the cheaper tier by the last checked date. Equivalent-benchmark diffusion "
               "is not computed.")

    with st.expander("Data coverage and limitations", expanded=False):
        st.dataframe(pd.DataFrame(_csv("coverage")), hide_index=True)
        checks = _csv("evidence_check")
        counts = pd.Series([r["status"] for r in checks]).value_counts().to_dict()
        st.write(f"Evidence strings checked against local captures: {counts}")
        st.markdown("\n".join([
            "- Perplexity: live page returned HTTP 403 to the capture; archived pricing pages did not render prices.",
            "- xAI: one dated announcement (Oct 2026); archived plan pages did not render prices.",
            "- Microsoft: Copilot Pro launch only (Jan 2024); the Spanish M365 Premium price is an unverified transcription.",
            "- No plan documents a token-denominated allowance, so API-equivalent plan value is not computed; "
            "Claude API credits are reported at face value only.",
            "- Wayback snapshot geography is not documented; such rows are labelled USD reference, not US."]))


def laboratory(result, cfg):
    st.caption("ASSUMED · One subscriber over 30 days. All fees are EUR net of tax. The active M2 scenario supplies cost and capacity.")
    regime = st.selectbox("Commercial response", REGIMES)
    with st.expander("Workload, allocation and commercial assumptions", expanded=True):
        a,b,c = st.columns(3)
        subscribers = a.number_input("Subscribers sharing the entire M2 fleet", 1, 100000000, 100000)
        fx = b.number_input("EUR per USD (scenario FX)", .01, 10., .90)
        anchor = c.number_input("Legacy monthly price anchor (EUR)", 0., 500., 20.)
        sessions = a.number_input("Human sessions per subscriber", 0, 100000, 100)
        jobs = b.number_input("Agent jobs per subscriber", 0, 100000, 5)
        human = a.number_input("M2 baskets per human session", .0001, 100., .01, format="%.4f")
        agent = b.number_input("M2 baskets per agent job", .0001, 100., .2, format="%.4f")
        overhead = a.number_input("Other monthly cost (EUR)", 0., 1000., 2.)
        margin = b.slider("Target margin", 0., .95, .20)
        frontier = c.checkbox("Assume frontier capability supplied")
        reference = a.number_input("Reference cost (EUR/basket)", 0., 1000., 5.)
        share = b.slider("Share of cost savings passed through", 0., 1., .50)
        surcharge = c.number_input("Scarcity surcharge (EUR)", 0., 500., 0.)
        premium = c.number_input("Frontier premium (EUR)", 0., 500., 80.)
    supply = Supply.from_m2(result, cfg["days"], subscribers, fx)
    work = Workload(sessions, jobs, human, agent)
    unit_cost = "unknown" if supply.eur_per_basket is None else f"{supply.eur_per_basket:.2f}"
    st.caption(f"One basket = one million generated tokens plus the selected M2 prompt burden. Equal fleet allocation: {supply.baskets_per_subscriber:.2f} baskets per subscriber. Scenario cost: {unit_cost} EUR/basket.")
    st.subheader("Subscription feasibility")
    grid = thresholds(supply, work, overhead, margin)
    labels = {"fee": "Fee (EUR)", "subscriber_cost": "Cost/user (EUR)", "required_fee": "Required fee (EUR)",
              "break_even_unit_cost": "Break-even EUR/basket", "max_baskets": "Basket ceiling",
              "max_sessions": "Session ceiling*", "max_agent_jobs": "Job ceiling*",
              "physically_possible": "Capacity sufficient", "feasible": "Meets margin and capacity"}
    st.dataframe(pd.DataFrame(grid)[list(labels)].rename(columns=labels).round(2), hide_index=True)
    st.caption("* Each workload ceiling reserves the requested volume of the other workload. Fractional counts are subscriber averages. "
               "Required fee = (inference cost + other cost) / (1 − margin): a feasibility condition, not a price forecast. "
               "EUR 5/10/20/100 are illustrative thresholds, not observed or Spotify prices.")
    offer = commercial(supply, work, regime, anchor, overhead, margin, reference_cost=reference,
                       pass_through=share, scarcity_surcharge=surcharge, frontier_premium=premium, frontier=frontier)
    a,b,c = st.columns(3)
    a.metric("Illustrative monthly fee", f"€{offer['fee']:.2f}")
    for col, key, label in [(b, "sessions_served", "Human sessions served"), (c, "jobs_served", "Agent jobs served")]:
        col.metric(label, "Unknown" if offer[key] is None else f"{offer[key]:.1f}")
    st.subheader("Affordability requirements")
    a,b,c = st.columns(3)
    budget = a.selectbox("Monthly threshold (EUR)", [5,10,20], index=2)
    capability = b.selectbox("Minimum capability assumed", ["legacy","frontier"])
    alternatives = c.selectbox("Assumed equivalent provider count", [None,0,1,2,3], format_func=lambda x:"Unknown" if x is None else str(x))
    min_sessions = a.number_input("Minimum human sessions", 0, 100000, 100)
    min_jobs = b.number_input("Minimum agent jobs", 0, 100000, 0)
    dimensions = affordability(offer,supply,budget,capability,min_sessions,min_jobs,alternatives)
    st.table([{"Dimension": k, "Result": "Unknown" if v is None else ("Meets" if v else "Below requirement")} for k,v in dimensions.items()])
    st.caption("Illustrative thresholds. Human sessions and agent jobs have finite budgets. Change the p99 service contract in the inference laboratory.")
