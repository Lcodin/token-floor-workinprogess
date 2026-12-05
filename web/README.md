# TOKEN-FLOOR web

Public research frontend. Reads versioned JSON exported from the backend and never runs the engine.
See `../FRONTEND_DATA_CONTRACT.md` and `../FRONTEND_DESIGN.md`.

```bash
cd web
npm install
npm run data        # optional: re-export JSON from data/processed (Python 3, stdlib only)
npm run dev         # development server → http://localhost:3100
# or the production static build:
npm run build       # writes web/out/
npm run start       # serves web/out/ → http://localhost:3100
npm run typecheck
npm run build:pages # static build for GitHub Pages under /token-floor-workinprogess/ (see below)
```

## Deploying to GitHub Pages (project site)

The site can be served from a subpath such as `https://<user>.github.io/token-floor-workinprogess/`.

- `NEXT_PUBLIC_BASE_PATH` (default empty) sets Next's `basePath` and `assetPrefix` in `next.config.ts`;
  `output: "export"` and `trailingSlash: true` stay on.
- `npm run build:pages` runs `scripts/build-pages.mjs`, which builds with `NEXT_PUBLIC_BASE_PATH=/token-floor-workinprogess`
  (set the variable yourself to use another repository name, e.g. `NEXT_PUBLIC_BASE_PATH=/my-repo npm run build:pages`).
- Every URL the app builds by hand (`fetch` of `/data/*.json` and `/geo/*.json`, plain `<a href>` links in the nav,
  footer and section links) goes through `withBase()` in `src/lib/paths.ts`. Next prefixes `/_next/` assets, fonts
  and the icon itself. New hand-built root-relative URLs must use `withBase()`.
- `public/.nojekyll` is copied into `out/` (and the script re-creates it if missing), so Pages serves `_next/`.
- Publish the contents of `out/` (for example to a `gh-pages` branch or with the Pages artifact action). Deployment
  itself is not automated here.
- Local check of a Pages build: copy `out/` to `<tmp>/token-floor-workinprogess/`, run `python -m http.server 3200` from `<tmp>` and
  open `http://localhost:3200/token-floor-workinprogess/`. Run `npm run build` again afterwards before `npm run start`
  (`out/` holds whichever build ran last).
- `npm run build` / `npm run start` are unchanged: empty base, `http://localhost:3100`.

Screenshots of the current build are in `screenshots/`.
