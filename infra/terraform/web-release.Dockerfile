FROM node:22-bookworm-slim AS build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
COPY docs/contracts/reference/ /app/docs/contracts/reference/
ARG VITE_VIETMAP_TILEMAP_KEY
ARG VITE_VOICE_WS_ORIGIN
ARG VITE_GSM_RELEASE_SHA
ENV VITE_API_BASE_URL="" VITE_GSM_WEB_SESSION=1 VITE_VOICE_TURN_TAKING=1
RUN npm run build

FROM scratch
COPY --from=build /app/frontend/dist/ /release/frontend/dist/
COPY compose.pilot.yml compose.production.yml /release/
CMD ["/unused"]
