#!/usr/bin/env bash
# Last step of the nightly workflow. Compares composer.lock with the committed one, then:
#   every step succeeded: commits the new lock to the branch the run started from
#   a step failed:        pushes the new lock to auto-update/<date>-<run id> and opens a pull request
# UPDATE, AUDIT, SETUP and SMOKE hold the outcome of those workflow steps. Any outcome but "success", including a skip, is a failure.
# The new lock also goes to a pull request when the branch moved during the run, because it was tested against the old branch.
# Fails the run when a step failed.
set -euo pipefail
cd "$(dirname "$0")/.."

export GIT_{AUTHOR,COMMITTER}_NAME="github-actions[bot]" GIT_{AUTHOR,COMMITTER}_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"

declare -A labels=([UPDATE]="Composer update" [AUDIT]="Audit" [SETUP]="Set up test site" [SMOKE]="Smoke test")
failed=""
for step in UPDATE AUDIT SETUP SMOKE; do
	if [ "${!step}" != success ]; then failed+="${labels[$step]}, "; fi
done
failed=${failed%, }
# The steps after a failed update are skipped, so the update is the only failure worth naming.
[ "$UPDATE" = success ] || failed=${labels[UPDATE]}

if git diff --quiet composer.lock; then
	echo "composer.lock is unchanged."
	[ -z "$failed" ] || { echo "::error::Failed: $failed"; exit 1; }
	exit 0
fi

changes=$(jq -rn --slurpfile old <(git show HEAD:composer.lock) --slurpfile new composer.lock '
	def versions: [.packages[], (."packages-dev" // [])[]] | map({key: .name, value: .version}) | from_entries;
	($old[0] | versions) as $o | ($new[0] | versions) as $n
	| ($o + $n | keys[]) | select($o[.] != $n[.])
	| "\(.): \($o[.] // "none") -> \($n[.] // "none")" | gsub("[[:cntrl:]]"; "")')
echo "$changes"
git commit --quiet -m "Update dependencies" -m "$changes" composer.lock

case "${UPDATE_MODE:-direct}" in
    direct|pr) ;;
    *) echo "Unknown publication mode"; exit 1 ;;
esac
if [[ ${SECURITY:-false} == true ]]; then
    branch="security/$GITHUB_SHA-$(git rev-parse --short=16 HEAD:composer.lock)"
    existing=$(gh pr list --state open --base "$GITHUB_REF_NAME" --head "$branch" --json url --jq '.[0].url // empty')
    if [[ -n "$existing" ]]; then
        echo "Review the existing security PR: $existing"
        test -z "$failed"
        exit
    fi
    git push origin "HEAD:refs/heads/$branch"
    title="Targeted security update"
    if [[ -n "$failed" ]]; then title="Security update needs review: $failed"; fi
    url=$(gh pr create --base "$GITHUB_REF_NAME" --head "$branch" --title "$title" --body "$changes
Run: $GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID")
    echo "$url"
    [[ -z "$failed" ]] || exit 1
    if [[ ${UPDATE_MODE:-direct} == pr ]]; then
        test "$(gh api "repos/$GITHUB_REPOSITORY/commits/$GITHUB_REF_NAME" --jq .sha)" = "$GITHUB_SHA"
        gh pr merge "$url" --auto --merge --match-head-commit "$(git rev-parse HEAD)"
    fi
    exit 0
fi
if [[ -z "$failed" && ${UPDATE_MODE:-direct} == pr ]]; then
    branch="routine/$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
    git push origin "HEAD:refs/heads/$branch"
    url=$(gh pr create --base "$GITHUB_REF_NAME" --head "$branch" --title "Routine dependency update" --body "$changes")
    echo "$url"
    test "$(gh api "repos/$GITHUB_REPOSITORY/commits/$GITHUB_REF_NAME" --jq .sha)" = "$GITHUB_SHA"
    gh pr merge "$url" --auto --merge --match-head-commit "$(git rev-parse HEAD)"
    exit 0
fi

if [ -z "$failed" ]; then
	# A push that is not a fast-forward fails, so a lock tested against the old branch never lands.
	if git push origin "HEAD:$GITHUB_REF_NAME"; then
		exit 0
	fi
	failed="Push to $GITHUB_REF_NAME (it moved during the run, or the push was refused)"
fi

branch="auto-update/$(date -u +%F)-$GITHUB_RUN_ID"
git switch --quiet --create "$branch"
git push origin "$branch"
gh pr create --base "$GITHUB_REF_NAME" --head "$branch" --title "Dependency update failed: $failed" --body "$(
	printf 'Failed: %s\n\nRun: %s/%s/actions/runs/%s\n\nUpdated packages:\n\n%s\n' \
		"$failed" "$GITHUB_SERVER_URL" "$GITHUB_REPOSITORY" "$GITHUB_RUN_ID" "$changes"
)"
echo "::error::Failed: $failed"
exit 1
