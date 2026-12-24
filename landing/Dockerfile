FROM nginx:1.29.3-alpine

RUN rm -f /etc/nginx/conf.d/default.conf

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY rotate-logs.sh /usr/local/bin/rotate-logs.sh
RUN chmod 755 /usr/local/bin/rotate-logs.sh
COPY docker-entrypoint.d/40-logrotate.sh /docker-entrypoint.d/40-logrotate.sh
RUN chmod 755 /docker-entrypoint.d/40-logrotate.sh

COPY site/ /usr/share/nginx/html/

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/healthz || exit 1
