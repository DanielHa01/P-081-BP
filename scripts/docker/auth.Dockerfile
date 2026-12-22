FROM node:22-bookworm-slim
RUN --mount=type=cache,target=/root/.npm npm install --global firebase-tools@15.36.0
WORKDIR /app
COPY scripts/docker/firebase.json scripts/docker/auth-entrypoint.sh scripts/docker/otp.mjs ./
ENTRYPOINT ["sh", "/app/auth-entrypoint.sh"]
