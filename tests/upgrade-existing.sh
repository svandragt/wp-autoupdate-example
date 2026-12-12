#!/usr/bin/env bash
# Exercise the candidate on a database already running the previous paid plugins.
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true
source bin/site-mode.sh
base=HEAD
if [[ -n ${WP_CLI:-} ]]; then
    export DB_NAME=upgrade_test
elif [[ $GITHUB_EVENT_NAME != pull_request ]] || ! git cat-file -e HEAD^1:private/plugins.json 2>/dev/null; then
    exit 0
fi
if [[ -z ${WP_CLI:-} ]] && git diff --quiet HEAD^1 HEAD -- private/ composer.json composer.lock; then
    exit 0
fi
if [[ -z ${WP_CLI:-} ]]; then base=HEAD^1; fi
previous=$(mktemp -d)
git archive "$base" | tar -x -C "$previous"
(
    cd "$previous"
    python3 bin/archives.py
    if [[ -n ${WP_CLI:-} ]]; then
        composer install --no-dev --no-interaction
    else
        composer install --no-interaction
    fi
    TEST_PID_FILE="$previous/server.pid" WP_HOME=http://localhost:8081 bin/setup-test-site.sh
    WP_HOME=http://localhost:8081 tests/smoke.sh
    kill "$(cat server.pid)"
)
python3 bin/archives.py
if [[ -z ${WP_CLI:-} ]]; then composer install --no-interaction; fi
export WP_ENVIRONMENT_TYPE=local WP_HOME=http://localhost:8081
"${WP_CLI:-vendor/bin/wp}" --url="$WP_HOME" core update-db "${network[@]}"
php -S localhost:8081 -t public bin/router.php >"$RUNNER_TEMP/upgrade.log" 2>&1 &
server=$!
trap 'kill "$server"' EXIT
sleep 1
tests/smoke.sh
python3 - <<'PY'
import json, os
from pathlib import Path
import subprocess
manifest = Path('private/plugins.json')
for entry in (json.loads(manifest.read_text()) if manifest.exists() else {}).values():
    subprocess.run([os.getenv('WP_CLI', 'vendor/bin/wp'), '--url=http://localhost:8081', 'plugin', 'is-active',
                    entry['slug']] + (['--network'] if os.environ['WP_MULTISITE'] == 'true' else []), check=True)
PY
