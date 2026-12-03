"""Long-run competitive benchmark and independent posted-price allocation."""
from math import exp,log
from .production import bound

def power_product(scale, log_factor):
    if scale==0:
        return 0.
    exponent=log(scale)+log_factor
    if exponent>700 or exponent < -700:
        raise ValueError("Scenario exceeds the representable economic price/quantity range")
    return exp(exponent)

def demand(price, scale, anchor, elasticity):
    return power_product(scale,-elasticity*log(price/anchor))

def settle(capacity,cost,scale,anchor,elasticity,posted,differentiation):
    wanted=demand(posted,scale*differentiation,anchor,elasticity)
    commercial_served=min(wanted,capacity)
    common=dict(posted=posted,commercial_demand=wanted,commercial_served=commercial_served,
                rationed=wanted-commercial_served)
    if capacity==0 or cost is None:
        return dict(**common,clearing=None,equilibrium=None,premium=None,served=0.,spare=capacity,
                    utilization=None,regime="Unavailable")
    clearing=power_product(anchor,log(scale/capacity)/elasticity) if scale>0 else 0.
    price=max(cost,clearing)
    scarce=clearing>cost
    served=capacity if scarce else min(capacity,demand(price,scale,anchor,elasticity))
    return dict(**common,clearing=clearing,equilibrium=price,premium=price-cost,served=served,
                spare=max(0,capacity-served),utilization=served/capacity,
                regime="Scarcity" if scarce else "Abundance")

def curves(result, cfg, points=65):
    k=result["capacity"]
    if not k or not result["sustainable"] or not result["demand_scale"]:
        return []
    qmax=max(k,result["served"])*1.45
    values=[]
    for i in range(1,points+1):
        q=qmax*i/points
        inverse=power_product(cfg["anchor_price"],log(result["demand_scale"]/q)/cfg["elasticity"])
        values.append({"quantity":q,"inverse_demand":inverse})
    return values
