import type { NextConfig } from "next";

// Server-side proxy for the browser's same-origin calls. The browser never sees this value;
// it is read from the trusted env, never from a request header.
const apiInternalUrl =
  process.env.API_INTERNAL_URL ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "http://api:8000");

const nextConfig: NextConfig = {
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
