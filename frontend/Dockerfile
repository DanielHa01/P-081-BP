FROM node:22-bookworm-slim AS build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
COPY docs/contracts/reference/ /app/docs/contracts/reference/
ARG VITE_VIETMAP_TILEMAP_KEY
ARG VITE_CLOUDINARY_CLOUD_NAME=kvl1ks7t
ARG VITE_CLOUDINARY_UPLOAD_PRESET=gsm08_customer_avatars
ARG VITE_CLOUDINARY_FOLDER=gsm-08/avatars
ARG VITE_VOICE_WS_ORIGIN=wss://gsm-va2.duckdns.org
ENV VITE_API_BASE_URL="" \
    VITE_VIETMAP_TILEMAP_KEY=${VITE_VIETMAP_TILEMAP_KEY} \
    VITE_VOICE_WS_ORIGIN=${VITE_VOICE_WS_ORIGIN} \
    VITE_VOICE_TURN_TAKING=1
RUN npm run build

FROM nginx:1.28-alpine
ENV GSM_API_UPSTREAM=api:8000 NGINX_ENVSUBST_FILTER=^GSM_API_UPSTREAM$
COPY scripts/docker/nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/frontend/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=5s --timeout=3s --retries=12 \
  CMD wget -q -O /dev/null http://127.0.0.1/ready || exit 1
