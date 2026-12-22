FROM node:22-alpine AS build
WORKDIR /web
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm run build -- --mode admin

FROM nginx:alpine AS admin
COPY admin.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist-admin/ /usr/share/nginx/html/

FROM nginx:alpine AS chat
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist/ /usr/share/nginx/html/
