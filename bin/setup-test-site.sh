#!/usr/bin/env bash
# Builds a throwaway multisite from the installed packages and serves it with php -S.
# Needs a MySQL server. DB_HOST, DB_USER, DB_PASSWORD and DB_NAME select it (see wp-config.php).
set -euo pipefail
cd "$(dirname "$0")/.."

export WP_HOME="${WP_HOME:-http://localhost:8080}"
export WP_DEBUG=1
export WP_ENVIRONMENT_TYPE=local # Allows the default keys in wp-config.php.
unset WP_MULTISITE # The network constants must stay off until the network exists.
wp() { "${WP_CLI:-vendor/bin/wp}" --url="$WP_HOME" "$@"; }

rm -f wp-content/debug.log
wp db reset --yes
wp core multisite-install --title="Example" --admin_user=admin --admin_password=password \
	--admin_email=admin@example.com --skip-email --skip-config
export WP_MULTISITE=1
# The install stored the core URL (WP_SITEURL) as the home URL too.
wp option update home "$WP_HOME"
wp theme enable twentytwentyfive --network --activate
wp site create --slug=sub --title="Subsite"
wp post create --post_type=page --post_title="Smoke test" --post_name=smoke-test \
	--post_status=publish --post_content="smoke-test-ok"
wp core update-db --network
# Last, so a plugin that fails at runtime breaks the smoke test and not this setup.
wp plugin activate --all --network

nohup php -S "${WP_HOME#*://}" -t public bin/router.php >"${TMPDIR:-/tmp}/wp-autoupdate-example-server.log" 2>&1 &
if [[ -n ${TEST_PID_FILE:-} ]]; then printf "%s\n" "$!" > "$TEST_PID_FILE"; fi
echo "Serving $WP_HOME (pid $!)"
timeout 30 bash -c "until curl -s -o /dev/null '$WP_HOME/'; do sleep 0.5; done"
