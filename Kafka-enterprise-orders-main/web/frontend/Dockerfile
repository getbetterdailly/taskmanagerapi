FROM node:20 AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production && npm ci --only=development
COPY . .
RUN npm run build

FROM nginx:alpine
RUN apk add --no-cache curl

COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=builder /app/build /usr/share/nginx/html

RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /usr/share/nginx/html
USER appuser

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost/health || exit 1

CMD ["nginx", "-g", "daemon off;"]

