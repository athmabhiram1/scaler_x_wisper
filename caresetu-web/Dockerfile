# Standalone production build for the CareSetu Next.js frontend.
# No secrets baked in: only NEXT_PUBLIC_* build args are honoured, and the
# browser talks to the backend same-origin via the /backend/* rewrite in
# next.config.js (BACKEND_URL=http://api:8000 is supplied by compose).
FROM node:20-alpine

WORKDIR /app

# Install first (better layer caching). Uses package-lock.json when present.
COPY package.json package-lock.json* ./
RUN npm install

COPY . .

# NEXT_PUBLIC_* only — empty means same-origin (/backend/*) at runtime.
ARG NEXT_PUBLIC_API_URL=""
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}

# Bake the compose-internal API host into rewrites at build time
# (Next resolves rewrite destinations during `next build`, not per-request).
# Local `npm run dev` still defaults to http://localhost:8000 via next.config.js.
ARG BACKEND_URL=http://api:8000
ENV BACKEND_URL=${BACKEND_URL}

RUN mkdir -p ./public && npm run build

# Next standalone server does NOT bundle .next/static or public/ by default —
# without these, /_next/static/* 404s and pages render unstyled. (mkdir first
# so this never fails when public/ is empty/missing; cp — not COPY — because
# .dockerignore excludes .next from the build context, so COPY would read the
# host, not the freshly built output above.)
RUN mkdir -p .next/standalone/.next .next/standalone/public \
 && cp -r .next/static .next/standalone/.next/static \
 && cp -r public/. .next/standalone/public/

EXPOSE 3000
ENV PORT=3000 HOSTNAME=0.0.0.0 NODE_ENV=production

# Next standalone server (see output: "standalone" in next.config.js).
CMD ["node", ".next/standalone/server.js"]
