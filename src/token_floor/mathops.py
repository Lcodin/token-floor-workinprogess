from math import isfinite, log
from statistics import linear_regression

def task_price(input_rate, output_rate, inputs, outputs):
    """Rates per million tokens -> USD per million fixed requests."""
    if input_rate is None or output_rate is None:
        return None
    if not all(isfinite(x) and x > 0 for x in (input_rate, output_rate, inputs, outputs)):
        raise ValueError("positive finite rates and lengths required")
    return input_rate * inputs + output_rate * outputs

def implied_per_dollar(price, margin):
    if price <= 0 or not 0 <= margin < 1:
        raise ValueError("invalid price or revenue margin")
    return 1 / ((1 - margin) * price)

def decomposition(first, second):
    """Tuples (P,H,R,throughput_source). Missing or price-derived R is ineligible."""
    for p,h,r,source in (first,second):
        if source != "independent" or any(v is None or not isfinite(v) or v <= 0 for v in (p,h,r)):
            return None
    p,h,r,_ = first
    q,k,s,_ = second
    terms = [log(k/h), -log(s/r), log((q*s/k)/(p*r/h))]
    return terms, log(q/p)-sum(terms)

def forecasts(dates, prices, minimum):
    logs = [log(p) for p in prices]
    offsets = [(day-dates[0]).days for day in dates]
    for i in range(minimum,len(prices)):
        slope, intercept = linear_regression(offsets[:i],logs[:i])
        yield dict(date=dates[i].isoformat(), training_n=i, actual=logs[i],
                   persistence=logs[i-1], trend=intercept+slope*offsets[i])
