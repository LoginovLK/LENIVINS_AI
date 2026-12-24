#!/bin/sh
set -eu

mkdir -p /var/lib/logrotate
touch /etc/crontabs/root
if ! grep -q 'logrotate.*logrotate.d/nginx' /etc/crontabs/root; then
    echo "0 * * * * logrotate -s /var/lib/logrotate/status /etc/logrotate.d/nginx" >> /etc/crontabs/root
fi
crond -b -L /var/log/nginx/crond.log
