#!/bin/sh
set -eu

touch /etc/crontabs/root
if ! grep -q 'rotate-logs.sh' /etc/crontabs/root; then
    echo "0 * * * * /usr/local/bin/rotate-logs.sh" >> /etc/crontabs/root
fi
crond -b -L /var/log/nginx/crond.log
