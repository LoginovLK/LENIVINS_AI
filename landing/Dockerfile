FROM nginx:1.29.3-alpine

RUN apk add --no-cache logrotate \
    && rm -f /etc/nginx/conf.d/default.conf

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY logrotate.conf /etc/logrotate.d/nginx
RUN chmod 644 /etc/logrotate.d/nginx
COPY docker-entrypoint.d/40-logrotate.sh /docker-entrypoint.d/40-logrotate.sh
RUN chmod 755 /docker-entrypoint.d/40-logrotate.sh

COPY site/ /usr/share/nginx/html/

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/healthz || exit 1
