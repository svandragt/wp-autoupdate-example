#!/usr/bin/env bash
# Run only in an isolated CI checkout with a disposable database.
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true
test ! -e private/plugins.json || exit 0
source bin/site-mode.sh
python3 tests/fixture.py 1.0.0
composer update example/demo-pro --no-install --no-interaction
python3 bin/archives.py
composer install --no-dev --no-cache --no-interaction
test -f wp-content/plugins/demo-pro/demo-pro.php
composer update --dry-run --no-interaction
composer install --no-interaction
TEST_PID_FILE="$RUNNER_TEMP/fixture.pid" bin/setup-test-site.sh
tests/smoke.sh
curl -fsS "http://localhost:8080$fixture_url" | grep -F demo-pro-1.0.0
# Keep the network database and activation state, but start PHP with a fresh opcode cache.
kill "$(cat "$RUNNER_TEMP/fixture.pid")"
python3 tests/fixture.py 1.1.0
mv private/composer-packages/demo-pro-1.1.0.zip "$RUNNER_TEMP/new.zip"
python3 bin/update-plugin.py example/demo-pro "$RUNNER_TEMP/new.zip" --released 2021-01-01T00:00:00Z
composer install --no-interaction
export WP_ENVIRONMENT_TYPE=local WP_DEBUG=1
php -d opcache.enable_cli=0 -S localhost:8080 -t public bin/router.php >"$RUNNER_TEMP/fixture.log" 2>&1 &
server=$!
trap 'kill "$server"' EXIT
curl --retry 5 --retry-connrefused -fsS -o /dev/null http://localhost:8080/
tests/smoke.sh
curl -fsS "http://localhost:8080$fixture_url" | grep -F demo-pro-1.1.0
