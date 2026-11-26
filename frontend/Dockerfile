FROM node:24-slim AS base

# Run as the developer's user/group id (HOST_UID/HOST_GID from .env, default 1000, which the
# node image's built-in user already has) so the container can write to the bind mount and
# files it creates there (generated types, .svelte-kit) belong to the developer on Linux/WSL
# instead of root. --non-unique: the id may already exist in the image (e.g. group 20 on macOS).
ARG HOST_UID=1000
ARG HOST_GID=1000
RUN groupmod --non-unique --gid "$HOST_GID" node \
    && usermod --non-unique --uid "$HOST_UID" --gid "$HOST_GID" node
WORKDIR /app
RUN chown node:node /app
USER node

COPY --chown=node:node package.json package-lock.json ./
RUN --mount=type=cache,target=/home/node/.npm,uid=${HOST_UID},gid=${HOST_GID} npm ci --no-audit --no-fund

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
