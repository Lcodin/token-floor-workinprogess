import type { NextConfig } from "next";

// Static export: the site is plain files that read /data/*.json. Deployable to Vercel or any static host.
const nextConfig: NextConfig = {
  output: "export",
  images: { unoptimized: true },
  trailingSlash: true,
  reactStrictMode: true,
};

export default nextConfig;
