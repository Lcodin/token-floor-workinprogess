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
```

Screenshots of the current build are in `screenshots/`.
