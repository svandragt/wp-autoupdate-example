#!/usr/bin/env bash
set -euo pipefail
script=$PWD/bin/land-update.sh
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
export GITHUB_REF_NAME=main GITHUB_RUN_ID=123 GITHUB_RUN_ATTEMPT=1 GITHUB_REPOSITORY=test/site
export GITHUB_SERVER_URL=https://github.com UPDATE=success AUDIT=success SETUP=success SMOKE=success
export PATH="$root:$PATH"
printf '#!/bin/sh\necho "$*" >> "$LOG"\nif [ "$DUPLICATE" = true ] && [ "$2" = list ]; then echo existing; fi\nif [ "$1" = api ]; then echo "$GITHUB_SHA"; fi\n' > "$root/gh"
chmod +x "$root/gh"
for scenario in clean skipped incomplete moved pr security manual blocked duplicate; do
    cd "$root"
    git init -qb main "$scenario"
    cd "$scenario"
    export LOG="$PWD/requests"
    mkdir bin
    cp "$script" bin/
    printf '{"packages":[]}' >composer.lock
    git add .
    git -c user.name=test -c user.email=test@example.org commit -qm base
    git clone -q --bare . ../"$scenario.git"
    git remote add origin ../"$scenario.git"
    export GITHUB_SHA
    GITHUB_SHA=$(git rev-parse HEAD)
    git checkout -q --detach
    printf '{"packages":[{"name":"test/a","version":"1.0"}]}' >composer.lock
    export SMOKE=success AUDIT=success UPDATE_MODE=direct SECURITY=false DUPLICATE=false
    case "$scenario" in
        skipped) SMOKE=skipped ;;
        incomplete) AUDIT=failure ;;
        moved) git -c user.name=test -c user.email=test@example.org commit --allow-empty -qm other; git push -q origin HEAD:main; git checkout -q "$GITHUB_SHA" ;;
        pr) UPDATE_MODE=pr ;;
        security) SECURITY=true UPDATE_MODE=pr ;;
        manual) SECURITY=true ;;
        blocked) SECURITY=true UPDATE_MODE=pr AUDIT=failure ;;
        duplicate) SECURITY=true UPDATE_MODE=pr DUPLICATE=true ;;
    esac
    expected=$(git ls-remote origin refs/heads/main | cut -f1)
    status=0
    bin/land-update.sh || status=$?
    actual=$(git ls-remote origin refs/heads/main | cut -f1)
    case "$scenario" in
        clean) [[ $status == 0 && $expected != "$actual" ]] ;;
        duplicate) [[ $status == 0 && $expected == "$actual" ]]; ! grep -q 'pr create' "$LOG" ;;
        manual) [[ $status == 0 && $expected == "$actual" ]]; grep -q 'pr create' "$LOG"; ! grep -q 'pr merge' "$LOG" ;;
        pr|security) [[ $status == 0 && $expected == "$actual" ]]; grep -q 'pr merge' "$LOG" ;;
        *) [[ $status != 0 && $expected == "$actual" ]]; grep -q 'pr create' "$LOG"; ! grep -q 'pr merge' "$LOG" ;;
    esac
done
