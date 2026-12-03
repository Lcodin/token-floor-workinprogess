import csv
import json
from dataclasses import replace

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


def simulator(cfg, profile, limits):
    """M2.2 event simulator page. Backend results only: token_floor.simulator does all the computing."""
    from token_floor.events import ScenarioSpec
    from token_floor.simulator import first_month_thresholds, load_config, month_label, run
    efficiencies, assumptions, scenarios, note = load_config()
    bases = ("Rental", "Owned")
    st.caption("CONDITIONAL on ASSUMED inputs · Deterministic monthly scenario paths 2026-01 to 2036-12. Not a forecast; "
               "no event has a probability. EUR net of tax; EUR 5/10/20 are illustrative thresholds, not observed or "
               f"Spotify prices. Rental starts at {cfg['rental_usd_gpu_hour']:g} USD/GPU-h (list reference 7.912; embeds "
               "lessor financing, utilisation risk and margin), Owned is amortized purchase plus facility and electricity at "
               f"capital_rate {cfg['capital_rate']:.0%} and residual_fraction {cfg['residual_fraction']:.0%} (ASSUMED; "
               "no observed series). The sidebar accounting basis does not change this page.")
    a, b, c = st.columns(3)
    scenario = a.selectbox("Event scenario", list(scenarios))
    efficiency = b.selectbox("Baseline efficiency case", list(efficiencies))
    regime = c.selectbox("Simulated commercial regime", REGIMES)
    rebound = st.number_input("Workload rebound (assumed elasticity)", 0., 2., assumptions.workload_rebound, step=.25,
                              help="At elasticity 0.5, doubling serving speed multiplies baskets per session and job by √2.")
    assumptions = replace(assumptions, workload_rebound=rebound)
    records = {basis: run(ScenarioSpec(efficiencies[efficiency], scenarios[scenario]), profile, {**cfg, "basis": basis},
                          assumptions, slo=limits) for basis in bases}
    frame = pd.DataFrame([dict(date=pd.Timestamp(month_label(r.month) + "-01"), month=month_label(r.month), basis=basis,
                               fee=r.outcomes[regime].fee_eur, eur_per_basket=r.outcomes[regime].eur_per_basket,
                               baskets_per_subscriber=r.outcomes[regime].baskets_per_subscriber,
                               sessions_served=r.outcomes[regime].sessions_served,
                               jobs_served=r.outcomes[regime].jobs_served, feasible=r.outcomes[regime].feasible,
                               rental_discount_pct=100*r.shocks["rental_discount"] if basis == "Rental" else None,
                               clipped=", ".join(r.clipped_channels), active_events=", ".join(r.active_events))
                          for basis in bases for r in records[basis]])
    left, right = st.columns(2)
    for col, field, title in ((left, "fee", "Illustrative monthly fee (EUR)"),
                              (right, "eur_per_basket", "Sustainable cost (EUR per basket)")):
        col.subheader(title)
        col.altair_chart(alt.Chart(frame).mark_line().encode(
            x=alt.X("date:T", title="Month", axis=alt.Axis(format="%Y")),
            y=alt.Y(field + ":Q", title=title, scale=alt.Scale(zero=False)), color="basis:N",
            tooltip=["month:N", "basis:N", alt.Tooltip(field + ":Q", format=".2f"), "active_events:N"]), width="stretch")
    st.subheader("Illustrative threshold table: Owned vs Rental")
    show = lambda m: "not reached by 2036-12" if m is None else month_label(m)
    every = lambda m: "never (infeasible in 2036-12)" if m is None else month_label(m)
    last = lambda m: "never infeasible" if m is None else month_label(m)
    rows = []
    for basis in bases:
        first = first_month_thresholds(records[basis], assumptions)
        for fee, r in first["cost_feasible"].items():
            own = first["regime_fee"][regime][fee]
            rows.append({"Basis": basis, "Threshold (EUR)": int(fee), "First reached in": show(r["first_reached"]),
                         "Last infeasible month": last(r["last_infeasible_month"]),
                         "Feasible every month from": every(r["feasible_every_month_from"]),
                         "Infeasible spells after first reached": "; ".join(f"{month_label(x)}..{month_label(y)}"
                                                                             for x, y in r["infeasible_spells"]) or "none",
                         f"{regime}: fee at or below threshold and feasible (first reached in)": show(own["first_reached"])})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption("Feasibility is not monotone in time: an event can undo it, so 'first reached in' is never read as 'feasible "
               "thereafter'; see the last infeasible month and the spells. Cost columns use households.thresholds() on each "
               "month's cost, capacity and workload, independent of regime. Regime fee column: the regime's own fee must "
               "also be at or below the threshold. With the default fixed workload and pass-through assumptions, the "
               "competitive fee has a EUR 15 floor. Changing the workload changes the potential saving per subscriber. Workload: "
               f"{assumptions.human_sessions:g} human sessions and {assumptions.agent_jobs:g} agent jobs per subscriber, "
               f"{assumptions.subscribers:,.0f} subscribers sharing the fleet (ASSUMED fleet-per-subscriber ratio), margin "
               f"{assumptions.margin:.0%}, workload_rebound {assumptions.workload_rebound:g} (ASSUMED). Under Rental, "
               "energy_shock has no effect; 'Demand surge' equals 'No events' in consumer outputs (it moves only market "
               "fields). The rental discount reduces only the tariff-adjusted GPU-hour quote. The model assumes "
               "residual capacity can be sold at sustainable cost.")
    clip = frame[(frame["clipped"] != "") & (frame["basis"] == "Rental")]
    st.write(f"Months with clipped event channels: {len(clip)}" + (f" ({clip['clipped'].iloc[0]} first)" if len(clip) else ""))
    sens = __import__("pathlib").Path(__file__).resolve().parents[1] / "data" / "processed" / "m2_2" / "sensitivity.csv"
    if sens.exists():
        with st.expander("Sensitivity (no events, 30%/yr unless varied; rebuilt by scripts/run_m2_2.py)", expanded=False):
            st.dataframe(pd.read_csv(sens, keep_default_na=False), hide_index=True)
            st.caption("First month at which the threshold is met. Every value is ASSUMED; subscribers is an ASSUMED "
                       "fleet-per-subscriber ratio. Capital-rate scenario labels (hyperscaler 6-8%, neocloud 10-13%) are ASSUMED; "
                       "only 9.00-9.25% coupons were verified.")
    with st.expander("Monthly path", expanded=False):
        st.dataframe(frame.drop(columns="date"), hide_index=True)
    st.caption(note)
