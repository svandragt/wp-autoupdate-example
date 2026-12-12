#!/usr/bin/env bash
# Builds a throwaway site from the installed packages and serves it with php -S.
# Needs a MySQL server. DB_HOST, DB_USER, DB_PASSWORD and DB_NAME select it (see wp-config.php).
set -euo pipefail
cd "$(dirname "$0")/.."

export WP_HOME="${WP_HOME:-http://localhost:8080}"
export WP_DEBUG=1
export WP_ENVIRONMENT_TYPE=local # Allows the default keys in wp-config.php.
source bin/site-mode.sh
wp() { "${WP_CLI:-vendor/bin/wp}" --url="$WP_HOME" "$@"; }

rm -f wp-content/debug.log
WP_MULTISITE=false wp db reset --yes
install_args=(--title=Example --admin_user=admin --admin_password=password --admin_email=admin@example.com --skip-email)
if [[ $WP_MULTISITE == true ]]; then
    WP_MULTISITE=false wp core multisite-install "${install_args[@]}" --skip-config
    wp theme enable twentytwentyfive --network --activate
    wp site create --slug=sub --title=Subsite
else
    wp core install "${install_args[@]}"
    wp theme activate twentytwentyfive
fi
wp option update home "$WP_HOME"
wp eval 'if (is_multisite() !== ("true" === getenv("WP_MULTISITE"))) { exit(1); }'
wp post create --post_type=page --post_title="Smoke test" --post_name=smoke-test \
	--post_status=publish --post_content="smoke-test-ok"
wp core update-db "${network[@]}"
# Last, so a plugin that fails at runtime breaks the smoke test and not this setup.
wp plugin activate --all "${network[@]}"

nohup php -S "${WP_HOME#*://}" -t public bin/router.php >"${TMPDIR:-/tmp}/wp-autoupdate-example-server.log" 2>&1 &
if [[ -n ${TEST_PID_FILE:-} ]]; then printf "%s\n" "$!" > "$TEST_PID_FILE"; fi
echo "Serving $WP_HOME (pid $!)"
timeout 30 bash -c "until curl -s -o /dev/null '$WP_HOME/'; do sleep 0.5; done"
