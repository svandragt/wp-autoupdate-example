#!/usr/bin/env bash
# Run only in an isolated CI checkout with a disposable database.
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true
test ! -e private/plugins.json || exit 0
python3 tests/fixture.py 1.0.0
composer update example/demo-pro --no-install --no-interaction
python3 bin/archives.py
composer install --no-dev --no-cache --no-interaction
test -f wp-content/plugins/demo-pro/demo-pro.php
composer update --dry-run --no-interaction
composer install --no-interaction
bin/setup-test-site.sh
tests/smoke.sh
curl -fsS http://localhost:8080/sub/ | grep -F demo-pro-1.0.0
