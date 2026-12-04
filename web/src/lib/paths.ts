/**
 * Base path for subpath hosting (GitHub Pages project site, e.g. /token-floor). Set at build time through
 * NEXT_PUBLIC_BASE_PATH; empty for local use. next/link, next/font, the icon and /_next/ assets are prefixed by Next
 * itself (basePath / assetPrefix); every URL the app builds by hand (fetch, plain <a href>) goes through withBase().
 */
export const BASE_PATH = (process.env.NEXT_PUBLIC_BASE_PATH ?? "").replace(/\/+$/, "");

/** Prefix a root-relative URL ("/data/x.json", "/lab/", "/#map") with the base path; other URLs pass through. */
export const withBase = (url: string): string => (url.startsWith("/") && !url.startsWith("//") ? `${BASE_PATH}${url}` : url);
