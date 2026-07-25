import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  async rewrites() {
    // Dev convenience: the browser talks to the Next origin; /api/attest/* is
    // proxied to the FastAPI monolith. Deployed, the web app hits the API
    // origin directly (decision #10: Vercel web + Fly/Railway API).
    const api = process.env.ATTEST_API_URL ?? "http://localhost:8000";
    return [{ source: "/api/attest/:path*", destination: `${api}/:path*` }];
  },
};

export default nextConfig;
