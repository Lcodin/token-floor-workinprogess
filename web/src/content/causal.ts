/**
 * Causal network content. Edge `kind` is the evidence status of the relationship in TOKEN-FLOOR:
 *  - identity:     true by construction (an accounting identity in the engine). Established.
 *  - model:        an M2/M2.2 engine channel. The direction is modelled; the size is an ASSUMED severity.
 *  - hypothetical: plausible and discussed, but NOT modelled. No size is implied.
 * Positions are layout coordinates (0-1) only.
 */
import type { LayerId } from "./geo";

export type EdgeKind = "identity" | "model" | "hypothetical";

export interface CNode {
  id: string;
  label: string;
  x: number;
  y: number;
  what: string;
  evidence: string;
  assumptions: string;
  uncertainty: "low" | "medium" | "high" | "unidentified";
  geography: LayerId[];
}

export interface CEdge {
  from: string;
  to: string;
  kind: EdgeKind;
  label: string;
}

export const CNODES: CNode[] = [
  { id: "geo", label: "Geopolitical events", x: 0.02, y: 0.16, what: "Conflicts, sanctions and alliances that change who can build or buy compute.", evidence: "No event history is estimated. Events enter only as named, dated ASSUMED scenarios.", assumptions: "Start, ramp, duration, recovery and persistence are chosen, not estimated. No probabilities.", uncertainty: "unidentified", geography: ["policy"] },
  { id: "trade", label: "Trade policies", x: 0.02, y: 0.5, what: "Tariffs and export controls on accelerators and fab equipment.", evidence: "No trade-policy history is estimated in the engine.", assumptions: "gpu_tariff 0.25 and rental_pass 0.4 in the tariff preset.", uncertainty: "high", geography: ["policy", "fabs"] },
  { id: "energy", label: "Energy markets", x: 0.02, y: 0.84, what: "Power prices and grid availability for data centres.", evidence: "Grid operators and interconnection queues were M0 discovery leads; no energy series is calibrated in the engine.", assumptions: "energy_shock 1.0 and power_loss 0.2 in the energy-crisis preset.", uncertainty: "high", geography: ["energy"] },
  { id: "semis", label: "Semiconductor supply", x: 0.25, y: 0.16, what: "Accelerators, HBM and advanced packaging reaching the serving fleet.", evidence: "No shipment data in the panel.", assumptions: "export_loss removes a share of effective capacity.", uncertainty: "unidentified", geography: ["fabs", "supply"] },
  { id: "hw", label: "Hardware prices", x: 0.25, y: 0.5, what: "Capex per GPU for owners; passed partly into rental quotes.", evidence: "Hardware inputs are registered engine parameters with units and bounds (config/m2.json, m2_parameters.json).", assumptions: "Accounting life 3–6 years and cost of capital 0–13% swept in M2.3.", uncertainty: "medium", geography: ["supply"] },
  { id: "eff", label: "Inference efficiency", x: 0.25, y: 0.84, what: "Tokens served per GPU-hour on a fixed workload.", evidence: "Throughput benchmark profile 95297 (February 2026) anchors the starting point.", assumptions: "Baseline progress 0% or 30%/yr enters exactly once; breakthroughs add declared deviations.", uncertainty: "high", geography: ["compute"] },
  { id: "capital", label: "Cost of capital", x: 0.25, y: 0.33, what: "Financing rate on owned hardware.", evidence: "Only 9.00–9.25% coupons were verified (Economist memo).", assumptions: "Scenario labels: hyperscaler 6–8%, neocloud 10–13%. Not anyone's WACC.", uncertainty: "high", geography: [] },
  { id: "rental", label: "GPU rental market", x: 0.5, y: 0.5, what: "On-demand rental price per GPU-hour.", evidence: "7.912 USD/GPU-h on-demand list price (February 2026 benchmark).", assumptions: "List price embeds lessor financing, utilisation risk and margin. Discounts 10%/75% are ASSUMED paths.", uncertainty: "medium", geography: ["datacentres", "compute"] },
  { id: "dc", label: "Data-centre capacity", x: 0.5, y: 0.2, what: "Effective serving capacity per subscriber.", evidence: "Starting capacity 2.84 baskets per subscriber-month from the engine at planned load 0.75.", assumptions: "grid_delay and export_loss shift it; fleet allocation to consumers is ASSUMED.", uncertainty: "high", geography: ["datacentres", "compute", "energy"] },
  { id: "demand", label: "Compute demand", x: 0.5, y: 0.84, what: "Market demand for inference across all users.", evidence: "Not identified: no quantity data.", assumptions: "demand_shock acts on the market layer only. Consumer outputs equal No events.", uncertainty: "unidentified", geography: [] },
  { id: "cost", label: "Inference costs", x: 0.74, y: 0.36, what: "EUR per basket on Owned and Rental bases.", evidence: "Engine output per month on both bases (see Economics). Never an observed provider cost.", assumptions: "FX 0.9 EUR/USD ASSUMED; USD and EUR data never converted.", uncertainty: "medium", geography: [] },
  { id: "comp", label: "Competitive dynamics", x: 0.74, y: 0.72, what: "Which commercial regime sets the posted fee.", evidence: "Observed: the USD 20 tier has not changed price in the panel.", assumptions: "Sticky / pass-through / scarcity / premium regimes are named ASSUMED regimes.", uncertainty: "unidentified", geography: [] },
  { id: "price", label: "Consumer subscription price", x: 0.97, y: 0.5, what: "The monthly fee: the research target.", evidence: "45 dated list prices; validation INCONCLUSIVE (no changes to predict).", assumptions: "Sustainable fee is a feasibility condition, not a forecast.", uncertainty: "high", geography: [] },
];

export const CEDGES: CEdge[] = [
  { from: "geo", to: "semis", kind: "hypothetical", label: "Sanctions restrict supply (premise of the scenario)" },
  { from: "geo", to: "energy", kind: "hypothetical", label: "Conflict moves energy prices" },
  { from: "trade", to: "semis", kind: "hypothetical", label: "Equipment controls slow fabs" },
  { from: "trade", to: "hw", kind: "model", label: "gpu_tariff raises capex" },
  { from: "semis", to: "dc", kind: "model", label: "export_loss removes capacity" },
  { from: "hw", to: "rental", kind: "model", label: "rental_pass into list rental" },
  { from: "hw", to: "cost", kind: "model", label: "Amortised capex per basket (Owned)" },
  { from: "capital", to: "cost", kind: "model", label: "Annuity at capital_rate (Owned)" },
  { from: "energy", to: "cost", kind: "model", label: "energy_shock on power bill (Owned only)" },
  { from: "energy", to: "dc", kind: "model", label: "power_loss curtails capacity" },
  { from: "eff", to: "cost", kind: "identity", label: "C = H / R: cost falls with throughput" },
  { from: "eff", to: "dc", kind: "model", label: "More baskets per GPU" },
  { from: "rental", to: "cost", kind: "identity", label: "Rental $/GPU-h ÷ baskets/GPU-h" },
  { from: "demand", to: "comp", kind: "model", label: "Market-clearing price (market layer)" },
  { from: "dc", to: "comp", kind: "model", label: "P = max(C, clearing(K))" },
  { from: "dc", to: "price", kind: "identity", label: "Feasible only if capacity ≥ load" },
  { from: "cost", to: "price", kind: "identity", label: "P_sust = (load·C + overhead)/(1−m)" },
  { from: "comp", to: "price", kind: "model", label: "Named regime sets the posted fee" },
  { from: "price", to: "demand", kind: "hypothetical", label: "Elasticity feedback (unidentified)" },
];

export const EDGE_STYLE: Record<EdgeKind, { color: string; dash?: string; label: string; desc: string }> = {
  identity: { color: "#3ee6ff", label: "Identity", desc: "True by construction in the engine" },
  model: { color: "#8fb0ff", label: "Engine channel", desc: "Direction modelled; size is an ASSUMED severity" },
  hypothetical: { color: "#9c8cff", dash: "0.5 4", label: "Hypothetical", desc: "Discussed, not modelled; no size implied" },
};
