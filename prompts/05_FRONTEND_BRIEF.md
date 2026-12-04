<!-- Verbatim frontend brief from the project owner (2026-12-04). FrontendDirector audits the site against it. The two visual references it mentions were never attached. -->

# TOKEN-FLOOR — Premium Frontend & Interactive Visual Experience

Act as an exceptional creative director, senior frontend engineer, data visualization specialist and interaction designer.

Your mission is to design and implement the entire visual experience of TOKEN-FLOOR, a public quantitative research platform exploring the future price of artificial intelligence.

I want this website to be visually outstanding, memorable, highly interactive and technically sophisticated.

Do not build another generic dashboard. I want a website that people discover, interact with, remember and share.

## 1. Project context and division of responsibilities

TOKEN-FLOOR explores how geopolitical, economic, technological and infrastructure developments could affect consumer AI subscription prices between 2026 and 2036.

The ultimate research question is whether artificial intelligence will become an affordable mass-market commodity comparable to Spotify, or whether infrastructure scarcity and increasing demand will keep prices elevated.

Codex is responsible for:

- Quantitative research.
- Economic modelling.
- Monte Carlo simulations.
- Data collection and validation.
- Statistical methodology.
- Simulation engine development.

You, Claude Code, are responsible for:

- Creative direction.
- Frontend architecture.
- UI/UX.
- Interactive visualizations.
- Geographic visualizations.
- Animations.
- Visual storytelling.
- Responsive design.
- Overall user experience.

Before starting, inspect the existing repository, AGENTS.md, README.md, DECISIONS.md, DATA_GAPS.md and available simulation outputs.

M2.3 was completed in commit `72c7243`. Codex may currently be working on M3.

Do not modify the quantitative engine or interfere with Codex's work. Use an isolated branch or Git worktree named `frontend-claude` if necessary.

Create a clean, documented interface between the quantitative backend and the frontend.

## 2. Visual references

I am attaching two visual references that I particularly like.

The first reference represents the desired dashboard aesthetic: a sophisticated, futuristic, dark financial intelligence interface with beautiful charts, high information density, subtle illumination and a premium technology feel.

The second reference represents the desired global visualization: a dark world map with illuminated geographic nodes, international connections, flowing particles and visible relationships between distant regions.

Treat these two references as the primary artistic direction.

Additional inspiration:

- https://lcodin.github.io/Accelerator-Radar/
- Linear
- Vercel
- Palantir
- Bloomberg Terminal, reimagined as a modern consumer-facing product
- Premium AI research and infrastructure websites

Inspect the provided screenshots carefully before implementing the design.

Do not directly copy them. Combine their strongest visual characteristics into a distinctive identity.

## 3. Overall creative direction

The website should feel like a global intelligence command centre dedicated to the economics of artificial intelligence.

The user should feel that they are observing a living, interconnected global economic system.

The design should combine:

- Cinematic dark-mode aesthetics.
- Financial-grade data visualizations.
- Interactive global intelligence maps.
- Real-time-looking data flows without falsely implying live data.
- Premium typography.
- Sophisticated motion design.
- Scientific credibility.
- Intuitive interaction.

Suggested colour palette:

- Main background: #060910.
- Secondary background: #0B111C.
- Panel background: #101927.
- Primary accent: electric cyan.
- Secondary accent: deep blue.
- Positive economic effects: emerald green.
- Adverse economic effects: amber and red.
- Neutral information: muted slate.
- Main typography: off-white.

Use subtle gradients, atmospheric lighting, fine grid patterns, restrained glass effects and carefully controlled glow.

Avoid generic SaaS templates, excessive purple gradients, repetitive oversized cards, excessive rounded corners, decorative stock imagery and emoji-based interface elements.

The website must have its own visual personality.

## 4. Homepage — The Future Price of Intelligence

The homepage should immediately communicate what TOKEN-FLOOR does.

Suggested headline:

"The Future Price of Intelligence."

Suggested subtitle:

"Exploring how geopolitics, infrastructure and technology will shape the cost of AI over the next decade."

Create a cinematic opening experience.

The first viewport should include:

- Minimal navigation.
- A strong editorial headline.
- A large interactive global map.
- Animated headline metrics.
- A visible introduction to the economic transmission mechanism.
- An invitation to explore the model.

Do not create a conventional marketing landing page with several screens of empty promotional copy before users can interact with the product.

The research platform itself is the main attraction.

As users scroll, progressively reveal:

- Historical AI subscription prices.
- The economics of inference.
- Projected conditional price trajectories.
- The Monte Carlo simulation laboratory.
- Global infrastructure dependencies.
- Conditions required for AI commoditization.
- Research methodology.

The experience should tell a coherent story through visualizations rather than long paragraphs.

## 5. Global Intelligence Map — Signature Feature

This is the most important visual component of the entire platform.

Build a beautiful, geographically accurate, interactive world map.

Explore MapLibre GL, deck.gl, D3.js, Three.js or alternative WebGL technologies, depending on which approach produces the strongest result.

The default view should feature:

- Dark oceans.
- Subtly illuminated continents.
- Fine geographic boundaries.
- Geographic coordinate grids.
- Glowing infrastructure nodes.
- Curved international connections.
- Animated particles travelling along connections.
- Pulsating event origins.
- Smooth zooming and panning.
- Interactive country and regional information.

Allow users to toggle between geographic layers:

- Semiconductor manufacturing.
- GPU supply chains.
- Data centre infrastructure.
- Energy infrastructure.
- AI compute capacity.
- Policy and regulatory events.
- Economic dependencies.

Use accurate geographic information where available.

Do not fabricate infrastructure locations.

### Causal transmission animations

The map must not simply display locations.

Its purpose is to explain how an event in one country can affect AI economics in another country.

For example, consider an illustrative semiconductor export restriction originating in the United States.

When the user selects this scenario:

1. The United States becomes highlighted.
2. An expanding pulse identifies the event origin.
3. Relevant international transmission connections illuminate.
4. Animated particles travel along the affected connections.
5. Affected countries and infrastructure nodes become highlighted.
6. A side panel explains the transmission mechanism.
7. Relevant economic variables update.
8. The subscription-price visualization updates using available model outputs.

The user should be able to follow the entire causal chain:

Political event → semiconductor availability → infrastructure capacity → inference costs → consumer AI pricing.

Distinguish between verified geographic relationships and hypothetical scenario transmission.

Use different visual treatments for positive and adverse economic impacts.

Where supported by evidence, the intensity of a connection should reflect its estimated importance. Otherwise, connection intensity must remain illustrative and must not imply a measured effect.

The map should be visually impressive even before all real datasets are available, but demonstration data must be explicitly labelled.

## 6. Motion design — Non-negotiable requirement

Animations are a fundamental part of the product.

I want the website to feel alive.

Implement a reusable motion system covering the following.

### Animated numbers

All major numerical indicators should animate from zero to their actual value when entering the viewport.

Examples include:

- Subscription price.
- Inference cost.
- Cost reduction.
- Number of simulations.
- GPU capacity.
- Scenario results.

Use smooth easing and tabular numeric typography.

When a parameter changes, animate from the previous value to the new value rather than unnecessarily restarting from zero.

### Animated charts

Line charts should progressively draw from left to right.

Area charts should reveal smoothly beneath their corresponding lines.

Bar charts should grow from their baseline.

Histogram bars should rise sequentially.

Donut charts should draw their arcs progressively.

Uncertainty bands should expand into their calculated ranges.

Chart axes, labels and legends should appear with subtle coordinated transitions.

### Monte Carlo animations

Create a visually impressive simulation experience.

When the simulation starts:

- Individual trajectories progressively appear.
- Thousands of possible outcomes are represented efficiently.
- The distribution of outcomes becomes visible.
- Percentile bands emerge.
- The median trajectory becomes highlighted.
- Relevant threshold crossings become visible.
- Summary statistics animate into their final values.

The experience should communicate how uncertainty accumulates over time.

The visualization must use actual calculated simulation paths when available, not randomly generated decorative curves presented as model outputs.

### Scroll animations

As users scroll:

- Sections should reveal progressively.
- Charts should animate when entering the viewport.
- Metrics should count upwards.
- Geographic nodes should activate.
- Causal diagrams should unfold.
- Relevant explanatory content should appear naturally.

Use subtle parallax, staggered entrance animations and coordinated transitions where appropriate.

### Micro-interactions

Include:

- Refined hover effects.
- Smooth tooltip entrances.
- Interactive chart crosshairs.
- Animated navigation indicators.
- Responsive buttons.
- Subtle pointer-following illumination where appropriate.
- Smooth transitions between scenarios.
- Expandable information panels.
- Animated switches and sliders.
- Replay controls for important visualizations.

Animations should look intentional and premium, not excessive or distracting.

Use requestAnimationFrame, GPU-accelerated rendering and appropriate animation libraries.

Respect prefers-reduced-motion.

## 7. Monte Carlo Laboratory

Build a dedicated interactive research workspace.

It should contain:

- Simulated price trajectories from 2026 to 2036.
- Individual simulation paths.
- P10, P50 and P90 trajectories when methodologically justified.
- Probability distributions conditional on model assumptions.
- Scenario comparisons.
- Threshold analysis.
- Parameter sensitivities.
- Tornado charts.
- Distribution histograms.
- Historical observations.
- Adjustable economic assumptions.

Include controls for:

- Hardware costs.
- Energy prices.
- Cost of capital.
- GPU useful life.
- Infrastructure growth.
- Technological efficiency.
- Consumption per subscriber.
- Demand growth.
- Competitive intensity.
- Commercial margins.

Provide scenario presets:

- Infrastructure Abundance.
- Balanced Growth.
- Infrastructure Scarcity.
- Custom Scenario.

When users change an assumption, update relevant charts, metrics and explanatory text smoothly.

Clearly distinguish:

- Inference cost.
- Economically sustainable subscription price.
- Conditional commercial subscription price.

Allow users to explore the economic viability of €100, €20, €10 and €5 monthly plans.

## 8. Interactive Causal Explorer

Create an animated network visualization showing what affects what.

The network should include nodes representing:

- Geopolitical events.
- Trade policies.
- Semiconductor supply.
- Energy markets.
- Hardware prices.
- Data centre capacity.
- Compute demand.
- Inference efficiency.
- Inference costs.
- Competitive dynamics.
- Consumer subscription prices.

Users should be able to select any node and see:

- Upstream drivers.
- Downstream consequences.
- Direction of influence.
- Available supporting evidence.
- Model assumptions.
- Uncertainty.
- Geographic dependencies.

Animate causal propagation through connections using travelling light pulses.

When a node is selected, dim unrelated parts of the network and illuminate the relevant transmission paths.

Use a clear distinction between established relationships, estimated relationships and hypothetical relationships.

## 9. Commodity Index

Create a dedicated visual experience exploring the central research question:

"When does AI become a commodity?"

Display the conditions required for sustainable affordable subscriptions.

Potential visualizations:

- Animated threshold indicators.
- Economic feasibility matrices.
- Hardware ownership versus rental comparisons.
- Cost breakdown waterfall charts.
- Sensitivity heatmaps.
- Price sustainability curves.
- Consumer affordability comparisons.

Use existing M2.3 outputs to build the first validated visualizations.

Do not invent a numerical commodity index or methodology. If no validated composite index exists, present its underlying indicators individually.

## 10. Research and transparency

The website must be scientifically credible.

Create a research section containing:

- Methodology.
- Data sources.
- Parameter registry.
- Historical observations.
- Validation results.
- Model limitations.
- Unresolved research questions.
- Reproducibility information.
- Repository links.

Integrate evidence indicators throughout the interface.

Users should be able to distinguish immediately between:

- Observed data.
- Estimated parameters.
- Conditional scenarios.
- Illustrative assumptions.
- Unsupported or inconclusive findings.

Attractive visual presentation must never obscure scientific limitations.

## 11. Technical architecture

Prefer a production-grade stack such as:

- Next.js.
- TypeScript.
- Tailwind CSS.
- Motion / Framer Motion.
- GSAP where advanced animation sequences are justified.
- Apache ECharts and/or D3.js.
- MapLibre GL and deck.gl.
- Three.js or React Three Fiber if justified.
- Lucide icons.

Choose the best compatible stack after inspecting the repository.

Do not install every suggested library unnecessarily.

Keep the frontend independent of the Python simulation engine.

Use versioned, documented data contracts and reusable visual components.

Prepare the project for eventual public deployment on Vercel.

Do not deploy publicly yet.

The website must work locally without requiring paid API services or exposing private credentials.

## 12. Performance and accessibility

The website must be visually ambitious but performant.

Requirements:

- Smooth scrolling.
- Efficient WebGL rendering.
- Lazy-loaded heavy components.
- Efficient rendering of thousands of simulation paths.
- Responsive desktop, tablet and mobile layouts.
- Keyboard navigation.
- Accessible colour contrast.
- Reduced-motion support.
- Meaningful loading and empty states.
- No unnecessary animation loops outside visible sections.
- No layout shifts caused by animated numerical values.

Target a smooth 60 FPS experience where the device allows it.

## 13. Implementation workflow

Do not simply generate a plan and stop.

Implement a working website.

First, inspect the repository and existing design references.

Then:

1. Establish the visual identity and frontend architecture.
2. Build the reusable animation system.
3. Implement the global map experience.
4. Build the homepage.
5. Build the Monte Carlo laboratory.
6. Build the causal explorer.
7. Connect available validated model outputs.
8. Implement research and methodology sections.
9. Run the website locally.
10. Inspect the rendered website using a real browser.
11. Capture desktop and mobile screenshots.
12. Critically evaluate the visual result.
13. Iterate until the result reaches a high visual standard.

Use Playwright or browser automation where available.

Do not consider the work finished merely because the application compiles.

Actually inspect the rendered visual result and interactions.

Verify that counters animate correctly, charts draw progressively, geographic connections move, controls work and scenario transitions are smooth.

## 14. Coordination with Codex

Codex is independently developing the quantitative model.

Preserve all existing scientific work.

Do not overwrite or refactor quantitative components without explicit authorization.

If M3 outputs are not yet available:

- Use validated M2.3 outputs wherever possible.
- Define the required future data contracts.
- Use isolated and explicitly labelled demonstration datasets for unfinished visual components.
- Document exactly what data Codex needs to provide.

Create `FRONTEND_DATA_CONTRACT.md` explaining the required integration interfaces.

Create `FRONTEND_DESIGN.md` documenting the design system and architecture.

Commit your work separately.

## 15. Final deliverables

Provide:

- A fully working local frontend.
- A premium homepage.
- An animated geographic intelligence map.
- An interactive Monte Carlo laboratory.
- A causal network explorer.
- A commodity economics section.
- A research and methodology section.
- Reusable motion and chart components.
- Responsive layouts.
- Screenshots of the actual rendered application.
- Exact local launch instructions.
- The local URL.
- A summary of completed and outstanding components.
- A list of data dependencies for Codex.

## Final quality standard

I do not want a website that looks like it was generated by asking an AI to create a dashboard.

I want a website that looks like a multidisciplinary team of exceptional designers, frontend engineers and quantitative researchers spent months building it.

The global map should be the signature visual experience.

The charts should be beautiful, interactive and animated.

The entire website should feel alive.

Make bold, thoughtful creative decisions. Do not ask me to approve every minor design choice.

Prioritize originality, visual quality, interaction design and scientific integrity.

Build something worth sharing publicly.

Start now.
