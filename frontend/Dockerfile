FROM node:24-slim AS base

# The node image's built-in user has uid 1000, so files created in the bind mount
# (generated types, .svelte-kit) belong to the developer on Linux/WSL instead of root.
WORKDIR /app
RUN chown node:node /app
USER node

COPY --chown=node:node package.json package-lock.json ./
RUN --mount=type=cache,target=/home/node/.npm,uid=1000,gid=1000 npm ci --no-audit --no-fund

EXPOSE 5173


FROM base AS dev
# npm install is a no-op when nothing changed; it picks up packages a teammate added.
CMD ["sh", "-c", "npm install --no-audit --no-fund --prefer-offline && exec npm run dev"]


FROM base AS build
COPY --chown=node:node . .
RUN npm run build


FROM nginx:1.30-alpine AS prod
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build /usr/share/nginx/html
