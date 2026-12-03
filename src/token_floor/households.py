"""Affordability uses total billed tokens in the chosen input/output mix."""
from .production import bound

def subscription(fee,low,high,heavy,overhead,margin,unit_cost):
    for k,v in (("fee",fee),("low",low),("high",high),("overhead",overhead)):
        bound(k,v,0,1e9)
    bound("heavy",heavy,0,1)
    bound("margin",margin,0,.999999)
    if high<low:
        raise ValueError("Heavy usage must be at least light usage")
    usage=(1-heavy)*low+heavy*high
    allowance=fee*(1-margin)-overhead
    ceiling=allowance/usage if usage else None
    spend=None if unit_cost is None else overhead+unit_cost*usage
    return dict(fee=fee,usage=usage,allowance=allowance,max_cost=ceiling,spend=spend,
                meets_margin=None if spend is None else spend<=fee*(1-margin),
                required_fee=None if spend is None else spend/(1-margin))

def indicators(result,cfg,profile):
    mix=1+profile.context/profile.generated
    cost=result["sustainable"]
    sub=subscription(cfg["monthly_budget"],cfg["usage_low"],cfg["usage_high"],cfg["heavy_share"],
                     cfg["subscription_overhead"],cfg["target_margin"],None if cost is None else cost/mix)
    gap=None if cost is None else result["posted"]/cost-1
    bill=result["posted"]/mix*sub["usage"]
    return dict(cost_per_total=None if cost is None else cost/mix,price_gap=gap,
                close=None if gap is None else abs(gap)<=cfg["cost_band"],monthly_api_bill=bill,
                affordable=bill<=cfg["monthly_budget"],substitutable=cfg["alternatives"]>=2 and cfg["quality_verified"],
                service_equivalent=result["eligible"] and cfg["quality_verified"],subscription=sub)
