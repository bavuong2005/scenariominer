import type { NextConfig } from "next";

// The browser calls the same host that served the page. Next forwards those
// paths to the API, so a LAN client is not sent to its own localhost:8000.
const apiOrigin = process.env.API_PROXY_TARGET || "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  experimental: {
    // Allow synchronous LLM parameter-assist calls (up to 45s+ tool loop) to finish without 30s proxy ECONNRESET.
    proxyTimeout: 120_000,
  },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${apiOrigin}/api/:path*` },
      { source: "/health", destination: `${apiOrigin}/health` },
      { source: "/health/services", destination: `${apiOrigin}/health/services` },
    ];
  },
};

export default nextConfig;
