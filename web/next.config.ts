import type { NextConfig } from "next";

// Static export: the site is plain files that read /data/*.json. Deployable to Vercel, GitHub Pages or any static host.
// NEXT_PUBLIC_BASE_PATH (default "") serves the site from a subpath, e.g. "/token-floor" for a GitHub Pages project
// site (`npm run build:pages`). Hand-built URLs use withBase() from src/lib/paths.ts.
const basePath = (process.env.NEXT_PUBLIC_BASE_PATH ?? "").replace(/\/+$/, "");

const nextConfig: NextConfig = {
  output: "export",
  basePath,
  assetPrefix: basePath || undefined,
  images: { unoptimized: true },
  trailingSlash: true,
  reactStrictMode: true,
};

export default nextConfig;
