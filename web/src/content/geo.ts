/**
 * Geographic reference layer (frontend-curated, contract `geo_reference` v0).
 *
 * INTEGRITY STATUS — read before reuse:
 *  - Every node is a CITY-LEVEL public reference location compiled by the frontend from general public knowledge.
 *    None is drawn from the TOKEN-FLOOR evidence panel. `verification: "pending"` and `source: null` until the
 *    research team attaches a dated primary source (FRONTEND_DATA_CONTRACT.md §geo). The UI badges them UNVERIFIED.
 *  - Nodes carry no capacity, MW or wafer figures on purpose: no such numbers are in the evidence panel.
 *  - Dependency links are qualitative ("A supplies B"); their drawn intensity is ILLUSTRATIVE, not measured.
 *  - Scenario transmission routes are ILLUSTRATIVE geography. The M2.2 engine is not spatial: it applies each
 *    channel to one global supply chain. Only the price panel beside the map shows model output.
 */

export type LayerId = "fabs" | "supply" | "datacentres" | "energy" | "compute" | "policy" | "dependencies";

export const LAYERS: Array<{ id: LayerId; label: string; short: string; color: string }> = [
  { id: "fabs", label: "Semiconductor manufacturing", short: "Fabs", color: "#3ee6ff" },
  { id: "supply", label: "GPU supply chain", short: "Supply", color: "#8fb0ff" },
  { id: "datacentres", label: "Data-centre markets", short: "Data centres", color: "#e8edf4" },
  { id: "energy", label: "Energy & grid", short: "Energy", color: "#ffb547" },
  { id: "compute", label: "AI compute campuses", short: "AI compute", color: "#34e0a1" },
  { id: "policy", label: "Policy & regulation", short: "Policy", color: "#ff5c6c" },
  { id: "dependencies", label: "Economic dependencies", short: "Links", color: "#9c8cff" },
];

export interface GeoNode {
  id: string;
  layer: Exclude<LayerId, "dependencies">;
  name: string;
  place: string;
  country: string; // ISO 3166-1 numeric, matches world-atlas feature ids
  lonlat: [number, number];
  role: string;
  verification: "pending";
  source: null;
}

const n = (
  id: string,
  layer: GeoNode["layer"],
  name: string,
  place: string,
  country: string,
  lonlat: [number, number],
  role: string,
): GeoNode => ({ id, layer, name, place, country, lonlat, role, verification: "pending", source: null });

export const NODES: GeoNode[] = [
  // Semiconductor manufacturing (leading-edge and notable logic fabs)
  n("tsmc-hsinchu", "fabs", "TSMC fabs", "Hsinchu Science Park", "158", [120.99, 24.78], "Leading-edge logic foundry"),
  n("tsmc-tainan", "fabs", "TSMC fabs", "Southern Taiwan Science Park, Tainan", "158", [120.27, 23.1], "Leading-edge logic foundry"),
  n("tsmc-az", "fabs", "TSMC Arizona", "Phoenix, Arizona", "840", [-112.15, 33.78], "Overseas logic fab"),
  n("jasm", "fabs", "JASM (TSMC joint venture)", "Kikuyo, Kumamoto", "392", [130.8, 32.88], "Overseas logic fab"),
  n("samsung-pt", "fabs", "Samsung foundry & memory", "Pyeongtaek", "410", [127.05, 37.02], "Logic foundry and DRAM"),
  n("samsung-taylor", "fabs", "Samsung foundry", "Taylor, Texas", "840", [-97.41, 30.57], "Overseas logic fab"),
  n("intel-or", "fabs", "Intel", "Hillsboro, Oregon", "840", [-122.95, 45.54], "Process R&D and fabs"),
  n("intel-az", "fabs", "Intel", "Chandler, Arizona", "840", [-111.89, 33.24], "Logic fabs"),
  n("intel-ie", "fabs", "Intel", "Leixlip", "372", [-6.5, 53.37], "Logic fabs"),
  n("intel-il", "fabs", "Intel", "Kiryat Gat", "376", [34.77, 31.61], "Logic fab"),
  n("smic", "fabs", "SMIC", "Shanghai", "156", [121.6, 31.2], "Logic foundry"),
  n("gf-dresden", "fabs", "GlobalFoundries", "Dresden", "276", [13.72, 51.12], "Logic foundry"),

  // GPU supply chain
  n("asml", "supply", "ASML", "Veldhoven", "528", [5.41, 51.42], "Lithography systems (EUV/DUV)"),
  n("sv-design", "supply", "Fabless accelerator design", "Santa Clara, California", "840", [-121.97, 37.37], "GPU and accelerator design (e.g. NVIDIA, AMD)"),
  n("hynix", "supply", "SK hynix", "Icheon", "410", [127.48, 37.26], "High-bandwidth memory (HBM)"),
  n("cowos", "supply", "Advanced packaging (CoWoS)", "Zhunan, Miaoli", "158", [120.87, 24.68], "2.5D packaging of accelerators with HBM"),
  n("micron", "supply", "Micron", "Boise, Idaho", "840", [-116.15, 43.53], "Memory (HQ and R&D)"),

  // Data-centre markets (city-level clusters)
  n("nova", "datacentres", "Northern Virginia", "Ashburn / Loudoun County", "840", [-77.49, 39.04], "Large data-centre market"),
  n("dfw", "datacentres", "Dallas–Fort Worth", "Texas", "840", [-96.8, 32.8], "Data-centre market"),
  n("phx", "datacentres", "Phoenix", "Arizona", "840", [-112.07, 33.45], "Data-centre market"),
  n("chi", "datacentres", "Chicago", "Illinois", "840", [-87.63, 41.88], "Data-centre market"),
  n("ore", "datacentres", "Columbia River", "Oregon", "840", [-121.18, 45.6], "Hyperscale campuses"),
  n("dub", "datacentres", "Dublin", "Ireland", "372", [-6.26, 53.35], "Data-centre market"),
  n("lon", "datacentres", "London / Slough", "United Kingdom", "826", [-0.6, 51.5], "Data-centre market"),
  n("fra", "datacentres", "Frankfurt", "Germany", "276", [8.68, 50.11], "Data-centre market"),
  n("ams", "datacentres", "Amsterdam", "Netherlands", "528", [4.9, 52.37], "Data-centre market"),
  n("par", "datacentres", "Paris", "France", "250", [2.35, 48.86], "Data-centre market"),
  n("sin", "datacentres", "Singapore", "Singapore", "702", [103.82, 1.35], "Data-centre market"),
  n("tyo", "datacentres", "Tokyo", "Japan", "392", [139.69, 35.69], "Data-centre market"),
  n("syd", "datacentres", "Sydney", "Australia", "036", [151.2, -33.87], "Data-centre market"),
  n("bom", "datacentres", "Mumbai", "India", "356", [72.88, 19.08], "Data-centre market"),
  n("gru", "datacentres", "São Paulo", "Brazil", "076", [-46.63, -23.55], "Data-centre market"),
  n("pek", "datacentres", "Beijing region", "China", "156", [116.4, 39.9], "Data-centre market"),
  n("jnb", "datacentres", "Johannesburg", "South Africa", "710", [28.05, -26.2], "Data-centre market"),

  // AI compute campuses (publicly announced; operational status and capacity NOT verified)
  n("abilene", "compute", "Large AI campus (announced)", "Abilene, Texas", "840", [-99.73, 32.45], "Announced frontier-training / inference campus"),
  n("memphis", "compute", "Large AI cluster (reported)", "Memphis, Tennessee", "840", [-90.05, 35.15], "Reported GPU supercluster"),
  n("richland", "compute", "Large AI campus (announced)", "Richland Parish, Louisiana", "840", [-91.76, 32.42], "Announced hyperscale AI campus"),
  n("mtpleasant", "compute", "Large AI campus (announced)", "Mount Pleasant, Wisconsin", "840", [-87.93, 42.71], "Announced AI datacentre"),
  n("abudhabi", "compute", "AI campus (announced)", "Abu Dhabi", "784", [54.6, 24.3], "Announced AI campus"),

  // Energy & grid
  n("ercot", "energy", "ERCOT", "Texas grid", "840", [-97.74, 30.27], "Grid operator; large-load interconnection queue"),
  n("pjm", "energy", "PJM Interconnection", "Mid-Atlantic grid", "840", [-75.4, 40.1], "Grid operator serving Northern Virginia"),
  n("eirgrid", "energy", "EirGrid", "Ireland", "372", [-7.6, 53.2], "Transmission operator; data-centre connection policy"),
  n("nordic", "energy", "Nordic hydro region", "Luleå", "752", [22.15, 65.58], "Low-cost renewable power for data centres"),
  n("hydroqc", "energy", "Hydro-Québec", "Québec", "124", [-71.2, 46.8], "Hydro power"),
  n("ttf", "energy", "TTF gas hub (virtual)", "Netherlands", "528", [5.9, 52.6], "European gas price reference"),
  n("raslaffan", "energy", "LNG export hub", "Ras Laffan", "634", [51.53, 25.9], "LNG supply to Europe and Asia"),

  // Policy & regulation (seats of the relevant authorities)
  n("us-bis", "policy", "US export controls (Commerce/BIS)", "Washington, DC", "840", [-77.04, 38.89], "Advanced-computing and semiconductor export rules"),
  n("eu-ai", "policy", "EU AI Act", "Brussels", "056", [4.35, 50.85], "AI regulation"),
  n("cn-mofcom", "policy", "China export controls (MOFCOM)", "Beijing", "156", [116.2, 39.75], "Critical-mineral export licensing (e.g. gallium, germanium)"),
  n("nl-export", "policy", "Dutch export licensing", "The Hague", "528", [4.3, 52.08], "Lithography equipment export rules"),
  n("jp-meti", "policy", "Japan export controls (METI)", "Tokyo", "392", [139.75, 35.67], "Semiconductor equipment export rules"),
];

export const NODE = Object.fromEntries(NODES.map((x) => [x.id, x])) as Record<string, GeoNode>;

/** Qualitative dependency links. `w` is an ILLUSTRATIVE drawing weight (0-1), not a measured flow. */
export interface GeoLink {
  from: string;
  to: string;
  what: string;
  w: number;
}

export const DEPENDENCIES: GeoLink[] = [
  { from: "asml", to: "tsmc-hsinchu", what: "Lithography tools", w: 1 },
  { from: "asml", to: "samsung-pt", what: "Lithography tools", w: 0.7 },
  { from: "asml", to: "intel-or", what: "Lithography tools", w: 0.6 },
  { from: "asml", to: "tsmc-az", what: "Lithography tools", w: 0.5 },
  { from: "sv-design", to: "tsmc-hsinchu", what: "Accelerator designs to foundry", w: 1 },
  { from: "tsmc-hsinchu", to: "cowos", what: "Logic dies to packaging", w: 1 },
  { from: "hynix", to: "cowos", what: "HBM stacks to packaging", w: 0.9 },
  { from: "samsung-pt", to: "cowos", what: "HBM / DRAM", w: 0.5 },
  { from: "cowos", to: "nova", what: "Accelerators to data centres", w: 0.9 },
  { from: "cowos", to: "dfw", what: "Accelerators to data centres", w: 0.6 },
  { from: "cowos", to: "abilene", what: "Accelerators to AI campuses", w: 0.8 },
  { from: "cowos", to: "memphis", what: "Accelerators to AI campuses", w: 0.6 },
  { from: "cowos", to: "fra", what: "Accelerators to data centres", w: 0.4 },
  { from: "cowos", to: "tyo", what: "Accelerators to data centres", w: 0.4 },
  { from: "cowos", to: "sin", what: "Accelerators to data centres", w: 0.4 },
  { from: "cowos", to: "pek", what: "Accelerators to data centres", w: 0.35 },
  { from: "pjm", to: "nova", what: "Grid power", w: 0.8 },
  { from: "ercot", to: "abilene", what: "Grid power", w: 0.7 },
  { from: "ercot", to: "dfw", what: "Grid power", w: 0.6 },
  { from: "eirgrid", to: "dub", what: "Grid power", w: 0.6 },
  { from: "ttf", to: "fra", what: "Gas-indexed power prices", w: 0.4 },
  { from: "raslaffan", to: "ttf", what: "LNG", w: 0.4 },
];

export type Polarity = "adverse" | "positive";

export interface TransmissionScenario {
  id: string;
  engine: string; // M2.2 scenario name in scenarios.json
  title: string;
  kicker: string;
  polarity: Polarity;
  origin: string[]; // node ids that pulse
  hops: Array<Array<{ from: string; to: string }>>; // staged waves
  countries: string[]; // ISO numeric highlighted as affected
  chain: Array<{ stage: string; text: string }>; // Event → ... → price
  channel: string; // engine channel name(s)
  note?: string;
}

export const TRANSMISSION: TransmissionScenario[] = [
  {
    id: "export",
    engine: "Semiconductor export restrictions",
    title: "Semiconductor export restrictions",
    kicker: "Policy shock · capacity channel",
    polarity: "adverse",
    origin: ["us-bis"],
    hops: [
      [{ from: "us-bis", to: "nl-export" }, { from: "us-bis", to: "jp-meti" }, { from: "us-bis", to: "cowos" }],
      [{ from: "cowos", to: "pek" }, { from: "nl-export", to: "smic" }, { from: "jp-meti", to: "smic" }],
      [{ from: "cowos", to: "nova" }, { from: "cowos", to: "fra" }, { from: "cowos", to: "sin" }],
    ],
    countries: ["840", "156", "528", "392", "158"],
    chain: [
      { stage: "Event", text: "Export rules restrict advanced accelerators and tools to some destinations." },
      { stage: "Semiconductors", text: "Fewer accelerators reach the affected fleet; tool exports tighten." },
      { stage: "Capacity", text: "Engine channel export_loss removes a share of effective serving capacity." },
      { stage: "Inference cost", text: "Unit cost per basket is unchanged; the market-clearing price rises with scarcity." },
      { stage: "Subscription", text: "Capacity per subscriber falls below the planned load: no fee is feasible while it binds." },
    ],
    channel: "export_loss",
  },
  {
    id: "tariff",
    engine: "GPU tariff shock",
    title: "GPU import tariff",
    kicker: "Trade shock · hardware-cost channel",
    polarity: "adverse",
    origin: ["us-bis"],
    hops: [
      [{ from: "cowos", to: "nova" }, { from: "cowos", to: "dfw" }, { from: "cowos", to: "abilene" }],
      [{ from: "cowos", to: "memphis" }, { from: "hynix", to: "cowos" }],
    ],
    countries: ["840", "158", "410"],
    chain: [
      { stage: "Event", text: "A tariff is applied to imported accelerators." },
      { stage: "Hardware", text: "Engine channel gpu_tariff raises owned capex per GPU." },
      { stage: "Rental", text: "rental_pass passes a share of the tariff into the rental list price." },
      { stage: "Inference cost", text: "Cost per basket rises on both bases." },
      { stage: "Subscription", text: "The sustainable monthly fee rises while the tariff persists." },
    ],
    channel: "gpu_tariff, rental_pass",
  },
  {
    id: "energy",
    engine: "Energy crisis",
    title: "European energy crisis",
    kicker: "Commodity shock · energy channel",
    polarity: "adverse",
    origin: ["raslaffan", "ttf"],
    hops: [
      [{ from: "raslaffan", to: "ttf" }],
      [{ from: "ttf", to: "fra" }, { from: "ttf", to: "ams" }, { from: "ttf", to: "par" }, { from: "ttf", to: "lon" }, { from: "ttf", to: "dub" }],
    ],
    countries: ["276", "528", "250", "826", "372", "634"],
    chain: [
      { stage: "Event", text: "Gas and power prices spike." },
      { stage: "Energy", text: "Engine channel energy_shock raises the owned power bill; power_loss curtails capacity." },
      { stage: "Capacity", text: "Curtailment reduces effective capacity." },
      { stage: "Inference cost", text: "Owned cost per basket rises. Rental ignores energy_shock by construction; its rise comes from power_loss." },
      { stage: "Subscription", text: "Owned-basis sustainable fee rises for the crisis window." },
    ],
    channel: "energy_shock, power_loss",
    note: "The engine is global: placing this shock in Europe is illustrative geography only.",
  },
  {
    id: "grid",
    engine: "Grid connection delays",
    title: "Grid interconnection delays",
    kicker: "Infrastructure shock · capacity channel",
    polarity: "adverse",
    origin: ["pjm", "eirgrid", "ercot"],
    hops: [[{ from: "pjm", to: "nova" }, { from: "eirgrid", to: "dub" }, { from: "ercot", to: "abilene" }, { from: "ercot", to: "dfw" }]],
    countries: ["840", "372"],
    chain: [
      { stage: "Event", text: "New data-centre load waits longer for grid connection." },
      { stage: "Infrastructure", text: "Engine channel grid_delay postpones capacity additions." },
      { stage: "Capacity", text: "Effective capacity grows more slowly than planned." },
      { stage: "Inference cost", text: "Cost per basket is unchanged; scarcity can bind in the market layer." },
      { stage: "Subscription", text: "Consumer feasibility moves only if capacity per subscriber binds." },
    ],
    channel: "grid_delay",
  },
  {
    id: "efficiency",
    engine: "Efficiency breakthrough",
    title: "Inference efficiency breakthrough",
    kicker: "Technology shock · throughput channel",
    polarity: "positive",
    origin: ["sv-design"],
    hops: [
      [{ from: "sv-design", to: "nova" }, { from: "sv-design", to: "ore" }, { from: "sv-design", to: "dfw" }],
      [{ from: "sv-design", to: "lon" }, { from: "sv-design", to: "fra" }, { from: "sv-design", to: "tyo" }, { from: "sv-design", to: "sin" }],
      [{ from: "sv-design", to: "bom" }, { from: "sv-design", to: "gru" }, { from: "sv-design", to: "syd" }],
    ],
    countries: ["840", "826", "276", "392", "702", "356", "076", "036"],
    chain: [
      { stage: "Event", text: "A software/hardware advance raises tokens served per GPU-hour." },
      { stage: "Efficiency", text: "Engine channel speed_gain adds a declared deviation on top of the baseline path." },
      { stage: "Capacity", text: "Each GPU serves more baskets; effective capacity rises." },
      { stage: "Inference cost", text: "Cost per basket falls on both bases." },
      { stage: "Subscription", text: "The sustainable monthly fee falls — the commoditisation channel." },
    ],
    channel: "speed_gain",
    note: "Origin placed at a design hub for illustration; diffusion is global and instantaneous in the engine.",
  },
  {
    id: "rental",
    engine: "GPU rental discount 75%",
    title: "GPU rental price collapse",
    kicker: "Market shock · rental channel",
    polarity: "positive",
    origin: ["abilene", "memphis", "nova"],
    hops: [
      [{ from: "abilene", to: "dfw" }, { from: "memphis", to: "chi" }, { from: "nova", to: "lon" }],
      [{ from: "nova", to: "fra" }, { from: "nova", to: "dub" }, { from: "abilene", to: "phx" }],
    ],
    countries: ["840", "826", "276", "372"],
    chain: [
      { stage: "Event", text: "Excess capacity drives GPU rental quotes down (ASSUMED 75% peak cut)." },
      { stage: "Rental", text: "Engine channel rental_discount lowers USD/GPU-hour on the Rental basis only." },
      { stage: "Capacity", text: "Physical capacity is unchanged." },
      { stage: "Inference cost", text: "Rental cost per basket falls; Owned is unaffected." },
      { stage: "Subscription", text: "Low tiers become temporarily sustainable on Rental, then recover." },
    ],
    channel: "rental_discount",
  },
];
