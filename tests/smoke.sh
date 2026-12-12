#!/usr/bin/env bash
# Requests the key pages of the site that bin/setup-test-site.sh serves.
# Fails on a bad status, a missing expected string, or a PHP fatal in the debug log.
set -euo pipefail
cd "$(dirname "$0")/.."

source bin/site-mode.sh
base="${WP_HOME:-http://localhost:8080}"
failed=0

check() { # name, path, expected string
	local body status
	body=$(mktemp)
	status=$(curl -sS -o "$body" -w '%{http_code}' "$base$2" || true)
	if [ "$status" = 200 ] && grep -qF -- "$3" "$body"; then
		echo "ok   $1"
	else
		echo "FAIL $1: GET $2 returned HTTP $status, expected 200 and '$3'"
		failed=1
	fi
	rm -f "$body"
}

check "main site home" "/" "acme-example"
if [[ $WP_MULTISITE == true ]]; then
    check "subsite home" "/sub/" "acme-example"
fi
check "page" "/?pagename=smoke-test" "smoke-test-ok"
check "login" "/wp-login.php" "user_login"
check "REST API" "/?rest_route=/" '"namespaces"'

if fatal=$(grep -m1 -E 'PHP (Fatal|Parse error)' wp-content/debug.log 2>/dev/null); then
	echo "FAIL debug.log: $fatal"
	failed=1
else
	echo "ok   debug.log"
fi

for prefix in "" /sub; do
    for path in /private/composer-packages/demo-pro-1.0.0.zip /private/plugins.json /composer.lock; do
        status=$(curl -sS -o /dev/null -w "%{http_code}" "$base$prefix$path")
        case "$status" in 403|404) ;; *) echo "Private path returned $status"; failed=1 ;; esac
    done
done

exit "$failed"
