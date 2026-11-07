import type { NextConfig } from "next";

// Server-side proxy for the browser's same-origin calls. The browser never sees this value;
// it is read from the trusted env, never from a request header.
const apiInternalUrl =
  process.env.API_INTERNAL_URL ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "http://api:8000");

const nextConfig: NextConfig = {
  experimental: {
    // Next buffers a proxied request body and truncates it at this limit (10 MB by default).
    // A truncated multipart body reaches the API as a broken request: the API answers 400, the
    // proxy turns that into a 500 after a 30 s hang — instead of the API's own 413. Keeping the
    // proxy limit ABOVE the API's 10 MiB cap means an over-cap body is delivered whole and the API
    // stays the authority on the cap. Uploads do not use this proxy today (see ADR-013); this only
    // protects a future same-origin upload path.
    proxyClientMaxBodySize: "12mb",
  },
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${apiInternalUrl}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
