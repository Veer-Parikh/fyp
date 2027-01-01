FROM node:24-bookworm-slim@sha256:f3690d9da7fcdea20facb2f14f08cbd0f6e442164d8b4bae44f11e850597b48f AS base
WORKDIR /srv/ids

FROM base AS smoke
COPY infra/scripts/smoke.mjs ./
USER node
CMD ["node", "smoke.mjs"]

FROM base AS build
ENV NEXT_TELEMETRY_DISABLED=1
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM base AS production
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build --chown=node:node /srv/ids/.next/standalone ./
COPY --from=build --chown=node:node /srv/ids/.next/static ./.next/static
COPY --from=build --chown=node:node /srv/ids/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
