#!/bin/sh
set -eu
# Le volume des identifiants est partagé uniquement avec Data Access.
umask 077
if [ ! -s /credentials/app ]; then
  if [ -s "$PGDATA/PG_VERSION" ]; then
    echo "Volume des identifiants manquant : restaurer la paire de volumes." >&2
    exit 1
  fi
  head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' > /credentials/app
fi
chown 1654:1654 /credentials/app
chmod 400 /credentials/app
export POSTGRES_PASSWORD="$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')"
export STOCK_PASSWORD="$(cat /credentials/app)"
umask 022
exec docker-entrypoint.sh postgres
