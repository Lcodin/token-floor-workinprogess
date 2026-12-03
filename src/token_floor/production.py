"""Physical and financial accounts for one shape of successful inference work."""
from dataclasses import dataclass
from math import floor, isfinite

def bound(name, value, low, high, *, positive=False):
    if not isfinite(value) or not low <= value <= high or (positive and value == 0):
        raise ValueError(f"{name} must be finite and within [{low}, {high}]")
    return value

@dataclass(frozen=True)
class Profile:
    hardware: str
    precision: str
    context: int
    generated: int
    concurrency: int
    gpus: int
    output_tps: float  # Per physical GPU, complete mixed-workload run
    input_tps: float | None
    ttft: float
    e2e: float
    batch_limit: int | None = None

    def validate(self):
        for key in ("context","generated","concurrency","gpus"):
            v=getattr(self,key)
            bound(key,v,1,1e8)
            if int(v)!=v:
                raise ValueError(f"{key} must be integral")
        for key in ("output_tps","ttft","e2e"):
            bound(key,getattr(self,key),0,1e9,positive=True)
        if self.input_tps is not None:
            bound("input_tps",self.input_tps,0,1e9,positive=True)
        if self.batch_limit is not None:
            bound("batch_limit",self.batch_limit,1,1e9)
        if self.e2e<self.ttft:
            raise ValueError("Completion latency must cover first-token latency")

def amortization_per_hour(cfg, gpu_tariff=0.):
    """Owned hardware cost per GPU-hour: K = purchase*(1+tariff)+host, annuity over life n at rate r with an
    optional ASSUMED residual: (K - res*K*(1+r)^-n) * CRF(r, n) / 8760, CRF = r/(1-(1+r)^-n); exactly 1/n at r = 0."""
    k=cfg["gpu_purchase_usd"]*(1+gpu_tariff)+cfg["host_cost_gpu"]
    r,n,res=cfg["capital_rate"],cfg["life_years"],cfg["residual_fraction"]
    if r==0:
        return k*(1-res)/n/8760
    return (k-res*k*(1+r)**-n)*(r/(1-(1+r)**-n))/8760

def produce(p, cfg, shock, slo):
    p.validate()
    ttft,e2e=slo
    for v in slo:
        bound("latency limit",v,0,1e6,positive=True)
    eligible=p.ttft<=ttft and p.e2e<=e2e
    # Raw output already includes prompt processing. An independently supplied input
    # ceiling constrains the mix in custom profiles; never add two phase times here.
    tps=p.output_tps
    if p.input_tps is not None:
        tps=min(tps,p.input_tps*p.generated/p.context)
    rate=tps*(1+shock["speed_gain"])*cfg["serving_efficiency"]*3600/1e6
    hours=24*cfg["days"]
    nodes=floor(cfg["installed_gpus"]*cfg["inference_share"]/p.gpus)
    # Losses apply sequentially to the remaining supply; only complete nodes serve.
    retained=(1-shock["export_loss"])*(1-shock["supply_loss"])
    existing=floor(nodes*retained)
    new=floor(cfg["pipeline_nodes"]*retained)
    delay=cfg["delay_days"]+shock["grid_delay"]
    online_share=max(0,1-delay/cfg["days"])
    provisioned=(existing+new*online_share)*p.gpus
    uptime=cfg["hardware_availability"]*cfg["power_share"]*(1-shock["power_loss"])
    capacity=provisioned*hours*uptime*rate if eligible else 0
    duty=cfg["planned_load"]*uptime
    energy=cfg["energy_usd_kwh"]*(1+shock["energy_shock"])*cfg["pue"]
    variable=cfg["variable_usd_m"]+shock["compliance_usd_m"]
    if cfg["basis"]=="Rental":
        tariff_adjusted_rent=cfg["rental_usd_gpu_hour"]*(1+shock["gpu_tariff"]*shock["rental_pass"])
        fixed={"Node rental":tariff_adjusted_rent*(1-shock.get("rental_discount",0.))}
        incremental=variable
    else:
        fixed={"Hardware amortization":amortization_per_hour(cfg,shock["gpu_tariff"]),
               "Facility operations":cfg["facility_usd_gpu_hour"],"Idle electricity":cfg["idle_kw"]*energy}
        incremental=variable+(cfg["active_kw"]-cfg["idle_kw"])*energy/rate
    costs={}
    if eligible and duty>0:
        costs={name:value/(rate*duty) for name,value in fixed.items()}
        costs["Variable service"]=variable
        if cfg["basis"]=="Owned":
            costs["Active electricity increment"]=incremental-variable
    return dict(capacity=capacity,provisioned_gpus=provisioned,available_share=uptime,rate=rate,
                eligible=eligible,costs=costs,sustainable=sum(costs.values()) if costs else None,
                marginal=incremental if eligible and uptime>0 else None)
