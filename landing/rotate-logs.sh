#!/bin/sh
set -eu

LOG_DIR="${LOG_DIR:-/var/log/nginx}"
MAX_BYTES="${MAX_BYTES:-10485760}"
KEEP_ARCHIVES="${KEEP_ARCHIVES:-5}"

reopen_nginx() {
    if [ -f /run/nginx.pid ]; then
        kill -USR1 "$(cat /run/nginx.pid)" 2>/dev/null || true
    fi
}

rotate_one() {
    name="$1"
    file="$LOG_DIR/$name"
    [ -f "$file" ] || return 0
    size=$(wc -c < "$file" 2>/dev/null || echo 0)
    if [ "$size" -lt "$MAX_BYTES" ]; then
        return 0
    fi
    stamp=$(date +%Y%m%d-%H%M%S)
    rotated="$LOG_DIR/${name%.log}-$stamp.log"
    cp "$file" "$rotated"
    : > "$file"
    reopen_nginx
    gzip -f "$rotated" 2>/dev/null || true
    ls -1t "$LOG_DIR"/${name%.log}-*.log.gz "$LOG_DIR"/${name%.log}-*.log 2>/dev/null \
        | tail -n +"$((KEEP_ARCHIVES + 1))" \
        | while read -r old; do
            [ -n "$old" ] && rm -f -- "$old"
        done
}

rotate_one access.log
rotate_one error.log
