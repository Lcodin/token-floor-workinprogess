// Static build for a GitHub Pages project site served from /token-floor-workinprogess/ (override with NEXT_PUBLIC_BASE_PATH).
// Cross-platform (no cross-env): sets the env var and runs `next build`; out/ then holds the site and .nojekyll.
import { execSync } from "node:child_process";
import { existsSync, writeFileSync } from "node:fs";

const base = process.env.NEXT_PUBLIC_BASE_PATH || "/token-floor-workinprogess";
execSync("next build", { stdio: "inherit", env: { ...process.env, NEXT_PUBLIC_BASE_PATH: base } });
// public/.nojekyll is copied by Next; write it again in case public/ was pruned, so Pages serves _next/
if (!existsSync("out/.nojekyll")) writeFileSync("out/.nojekyll", "");
console.log(`Pages build ready in out/ for base path ${base}`);
