"""Deterministic scenario orchestration. Basket = 1M generated tokens plus its input."""
import json
from pathlib import Path
from .production import Profile, bound, produce
from .market import settle
from .households import indicators

ROOT=Path(__file__).resolve().parents[2]

def settings(name):
    return json.loads((ROOT/"config"/name).read_text(encoding="utf-8"))

BASE=settings("m2.json")
PRESETS=settings("m2_scenarios.json")
REGISTRY=settings("m2_parameters.json")
ZERO={name:0. for name in REGISTRY["shocks"]}

def profile_from_row(row):
    return Profile(row["hardware"],row["precision"],row["input_length"],row["output_length"],int(row["concurrency"]),row["gpus"],
                   float(row["output_tps_gpu"]),None,float(row["p99_ttft_s"]),float(row["p99_e2e_s"]))

def evaluate(profile,cfg=None,shocks=None,slo=(1.,10.)):
    cfg={**BASE,**(cfg or {})}
    shocks={**ZERO,**(shocks or {})}
    if set(cfg)!=set(BASE) or set(shocks)!=set(ZERO):
        raise ValueError("Unknown parameter")
    for section,values in (("settings",cfg),("shocks",shocks)):
        for name,(low,high,unit,meaning) in REGISTRY[section].items():
            bound(name,values[name],low,high)
    for name in ("installed_gpus","pipeline_nodes","gpus_per_node","alternatives"):
        if int(cfg[name])!=cfg[name]:
            raise ValueError(f"{name} must be a whole number")
    if cfg["basis"] not in ("Owned","Rental") or cfg["idle_kw"]>cfg["active_kw"]:
        raise ValueError("Check infrastructure basis and idle/active power")
    if type(cfg["quality_verified"]) is not bool or cfg["gpus_per_node"]!=profile.gpus:
        raise ValueError("Check quality flag and consistency of profile GPU count")
    result=produce(profile,cfg,shocks,slo)
    scale=(cfg["demand_m"]*(1+cfg["growth"])*(1+shocks["demand_shock"])*cfg["intensity"]*
           (1+shocks["speed_gain"])**cfg["rebound"])
    posted=cfg["commercial_price"]*(1+cfg["markup"])*(1-cfg["subsidy"])
    market=settle(result["capacity"],result["sustainable"],scale,cfg["anchor_price"],
                  cfg["elasticity"],posted,cfg["differentiation"])
    result.update(market,demand_scale=scale)
    result["indicators"]=indicators(result,cfg,profile)
    return result

def compare(profile,cfg,slo):
    return {name:evaluate(profile,cfg,shock,slo) for name,shock in PRESETS.items()}

def cost_sweep(profile,cfg,shocks,slo):
    return [{"Planned load":u,"USD per basket":evaluate(profile,{**cfg,"planned_load":u},shocks,slo)["sustainable"]}
            for u in (.1,.2,.3,.4,.5,.6,.7,.8,.9,1.)]
