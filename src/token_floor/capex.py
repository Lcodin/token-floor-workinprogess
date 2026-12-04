"""Quarterly hyperscaler capex from SEC XBRL company facts (OBSERVED data layer for M4a).

Pure functions, standard library only. Input: the raw fact entries of one XBRL tag (as stored in data/raw/m4a), each
`{start, end, val, accn, form, filed}`. Output: one record per fiscal quarter with the derivation spelled out.

Rules (time discipline):
- A period's value is the one in the EARLIEST filing that reports it (as first reported; later restated comparatives are
  never silently substituted). The latest-filed value is kept beside it so revisions stay visible.
- A quarter is the 3-month fact when the filing reports it; otherwise derived from year-to-date cumulatives:
  Q2 = YTD6 - YTD3, Q3 = YTD9 - YTD6, Q4 = FY - YTD9. Q1 is YTD3.
- A derived quarter becomes known only when its last component was filed: `filed` is the maximum component filing date.
- Missing quarters stay null. Nothing is interpolated.
"""
import calendar
from datetime import date, timedelta

FORMS = ("10-Q", "10-K", "10-Q/A", "10-K/A")
# Fiscal year end (month, day): read off the 10-K period of each filer (verified in raw data by `check_fiscal_year`).
FISCAL_YEAR_END = {"MSFT": (6, 30), "ORCL": (5, 31), "GOOGL": (12, 31), "AMZN": (12, 31), "META": (12, 31)}


def parse(day):
    return date.fromisoformat(day)


def add_months_end(first_day, months):
    """Last day of the month that is `months` months after the month of `first_day`, minus 1 month: i.e. the end of the
    period [first_day, first_day + months months)."""
    index = first_day.year * 12 + first_day.month - 1 + months - 1
    year, month = divmod(index, 12)
    return date(year, month + 1, calendar.monthrange(year, month + 1)[1])


def add_months_start(first_day, months):
    index = first_day.year * 12 + first_day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, 1)


def fiscal_year_start(ticker, fiscal_year):
    month, day = FISCAL_YEAR_END[ticker]
    return date(fiscal_year - 1, month, day) + timedelta(days=1)


def calendar_quarter(start, end):
    """Calendar quarter containing the midpoint of the period (the SEC frame convention), as 'YYYYQn'."""
    mid = start + (end - start) / 2
    return f"{mid.year}Q{(mid.month - 1) // 3 + 1}"


def index_entries(entries, pick):
    """Map (start, end) -> chosen entry. pick='first' keeps the earliest filing (ties: lowest accession number),
    'last' the latest. Only periodic-report forms are considered."""
    chosen = {}
    for e in entries:
        if e["form"] not in FORMS:
            continue
        key = (e["start"], e["end"])
        rank = (e["filed"], e["accn"])
        if key not in chosen or (rank < (chosen[key]["filed"], chosen[key]["accn"]) if pick == "first"
                                 else rank > (chosen[key]["filed"], chosen[key]["accn"])):
            chosen[key] = e
    return chosen


def component(entry):
    return {k: entry[k] for k in ("start", "end", "val", "accn", "form", "filed")}


def quarter_record(ticker, fiscal_year, n, table):
    """Value of fiscal quarter n (1-4) of `fiscal_year` from an indexed table, or None when it cannot be formed."""
    fy0 = fiscal_year_start(ticker, fiscal_year)
    q_start = add_months_start(fy0, 3 * (n - 1))
    q_end = add_months_end(q_start, 3)

    def ytd(k):
        if k == 0:
            return None
        return table.get((fy0.isoformat(), add_months_end(fy0, 3 * k).isoformat()))

    direct = table.get((q_start.isoformat(), q_end.isoformat()))
    derived = None
    if n == 1:
        derived = None
    else:
        hi, lo = ytd(n), ytd(n - 1)
        if hi is not None and lo is not None:
            derived = ([component(hi), component(lo)], hi["val"] - lo["val"])
    if direct is None and derived is None and n == 1:
        direct = ytd(1)
    if direct is None and derived is None:
        return None
    check = None
    if direct is not None and derived is not None:
        check = direct["val"] - derived[1]
    if direct is not None:
        comps, value, method = [component(direct)], direct["val"], "reported_3_month_fact"
    else:
        comps, value = derived
        method = f"derived_ytd{3 * n}_minus_ytd{3 * (n - 1)}" if n < 4 else "derived_fy_minus_ytd9"
    return dict(ticker=ticker, fiscal_year=fiscal_year, fiscal_quarter=n, fiscal_label=f"FY{fiscal_year}Q{n}",
                period_start=q_start.isoformat(), period_end=q_end.isoformat(),
                calendar_quarter=calendar_quarter(q_start, q_end), value_usd=value, method=method,
                components=comps, filed=max(c["filed"] for c in comps), cross_check_diff_usd=check)


def build_quarters(ticker, entries, first_year, last_year):
    """All fiscal quarters from fiscal year `first_year` to `last_year` that can be formed. Each record carries the
    as-first-reported value and, when it differs, the latest-filed value."""
    first = index_entries(entries, "first")
    last = index_entries(entries, "last")
    out = []
    for fy in range(first_year, last_year + 1):
        for n in (1, 2, 3, 4):
            rec = quarter_record(ticker, fy, n, first)
            if rec is None:
                continue
            latest = quarter_record(ticker, fy, n, last)
            rec["latest_filed_value_usd"] = latest["value_usd"] if latest and latest["value_usd"] != rec["value_usd"] else None
            rec["latest_filed"] = latest["filed"] if rec["latest_filed_value_usd"] is not None else None
            out.append(rec)
    return out


def check_fiscal_year(ticker, entries):
    """Evidence for FISCAL_YEAR_END: every annual 10-K fact (330-380 days, fp FY) must end on the declared date."""
    month, day = FISCAL_YEAR_END[ticker]
    bad = []
    for e in entries:
        if e["form"] == "10-K":
            s, t = parse(e["start"]), parse(e["end"])
            if 330 <= (t - s).days <= 380 and (t.month, t.day) != (month, day):
                bad.append((e["start"], e["end"]))
    return bad


def calendar_totals(records, quarters):
    """Sum value_usd by calendar quarter over the five filers, only where ALL tickers have a value (never a partial sum)."""
    by_q = {}
    for r in records:
        by_q.setdefault(r["calendar_quarter"], {})[r["ticker"]] = r
    tickers = sorted({r["ticker"] for r in records})
    out = {}
    for q in quarters:
        got = by_q.get(q, {})
        out[q] = sum(got[t]["value_usd"] for t in tickers) if all(t in got for t in tickers) else None
    return out
