#!/usr/bin/env bash
# Last step of the nightly workflow. Compares composer.lock with the committed one, then:
#   all checks passed: commits the new lock to the branch the run started from
#   a check failed:    pushes the new lock to auto-update/<date>-<run id> and opens a pull request
# AUDIT, SETUP and SMOKE hold the outcome of those workflow steps. Fails the run when a check failed.
set -euo pipefail
cd "$(dirname "$0")/.."

declare -A labels=([AUDIT]="Audit" [SETUP]="Set up test site" [SMOKE]="Smoke test")
failed=""
for step in AUDIT SETUP SMOKE; do
	if [ "${!step}" = failure ]; then failed+="${labels[$step]}, "; fi
done
failed=${failed%, }

if git diff --quiet composer.lock; then
	echo "composer.lock is unchanged."
	[ -z "$failed" ] || { echo "::error::Failed: $failed"; exit 1; }
	exit 0
fi

changes=$(jq -rn --slurpfile old <(git show HEAD:composer.lock) --slurpfile new composer.lock '
	def versions: [.packages[], (."packages-dev" // [])[]] | map({key: .name, value: .version}) | from_entries;
	($old[0] | versions) as $o | ($new[0] | versions) as $n
	| ($o + $n | keys[]) | select($o[.] != $n[.])
	| "\(.): \($o[.] // "none") -> \($n[.] // "none")"')
echo "$changes"

commit() {
	git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
		commit --quiet -m "Update dependencies" -m "$changes" composer.lock
}

if [ -z "$failed" ]; then
	commit
	git push origin "HEAD:$GITHUB_REF_NAME"
	exit 0
fi

branch="auto-update/$(date -u +%F)-$GITHUB_RUN_ID"
git switch --quiet --create "$branch"
commit
git push origin "$branch"
gh pr create --base "$GITHUB_REF_NAME" --head "$branch" --title "Dependency update failed: $failed" --body "$(
	printf 'Failed: %s\n\nRun: %s/%s/actions/runs/%s\n\nUpdated packages:\n\n%s\n' \
		"$failed" "$GITHUB_SERVER_URL" "$GITHUB_REPOSITORY" "$GITHUB_RUN_ID" "$changes"
)"
echo "::error::Failed: $failed"
exit 1
