#!/usr/bin/env bash
set -euo pipefail

: "${DISCOURSE_HOSTNAME:?Missing forum hostname}"
export RAILS_ENV=production
cd /var/www/discourse

# An image upgrade must never silently replace an incompatible database.
if [[ -e /shared/postgres_data/PG_VERSION ]] && [[ "$(cat /shared/postgres_data/PG_VERSION)" != 18 ]]; then
    echo 'Unsupported PostgreSQL data version; take a backup and follow the PostgreSQL upgrade runbook.' >&2
    exit 1
fi
install -d -m 0700 -o postgres -g postgres /shared/postgres_data
install -d -m 0755 -o postgres -g postgres /shared/postgres_run /shared/postgres_backup
if [[ ! -e /shared/postgres_data/PG_VERSION ]]; then
    sudo -E -u postgres /usr/lib/postgresql/18/bin/initdb --no-data-checksums --locale-provider=builtin --locale C.UTF-8 -D /shared/postgres_data
fi
mkdir -p /shared/state/logrotate /shared/state/anacron-spool
install -d -m 0755 -o redis -g redis /shared/redis_data
for directory in log/rails uploads backups tmp/backups tmp/restores; do
    install -d -m 0755 -o discourse -g www-data "/shared/$directory"
done

stop_databases() {
    redis-cli shutdown || true
    sudo -E -u postgres /usr/lib/postgresql/18/bin/pg_ctl -D /etc/postgresql/18/main -m fast -w stop || true
}
trap stop_databases EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
sudo -E -u postgres /usr/lib/postgresql/18/bin/pg_ctl -D /etc/postgresql/18/main -w start
sudo -E -u redis redis-server /etc/redis/redis.conf --daemonize yes
/usr/local/bin/create_db
# Complete migrations before either HTTP or background jobs can use the database.
su discourse -c 'bundle exec rake db:migrate'
su discourse -c 'SKIP_EMBER_CLI_COMPILE=1 bundle exec rake themes:update assets:precompile'
stop_databases
trap - EXIT TERM INT
exec /sbin/boot
