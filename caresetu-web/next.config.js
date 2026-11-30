/** @type {import('next').NextConfig} */
const BACKEND_URL = process.env.BACKEND_URL || "http://localhost:8000";

const nextConfig = {
  // Required by the compose Dockerfile (node .next/standalone/server.js).
  output: "standalone",
  async rewrites() {
    return [
      // Same-origin API prefix: browser calls /backend/..., Next proxies to
      // the FastAPI service (compose hostname `api`, local dev `localhost`).
      // Set BACKEND_URL=http://api:8000 inside docker compose.
      { source: "/backend/:path*", destination: `${BACKEND_URL}/:path*` },
      // Best-effort WS proxy for same-host deployments that support upgrade.
      // The VoiceRecorder defaults to NEXT_PUBLIC_API_WS for local dev since
      // plain `next dev` rewrite proxying of WS upgrades is not guaranteed.
      { source: "/ws/:path*", destination: `${BACKEND_URL}/ws/:path*` },
    ];
  },
};

module.exports = nextConfig;
