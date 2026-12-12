# Setup

## GitHub

1. Create a private repository from the template. Keep `main` as the default branch. Enable Issues and Actions.
2. Under **Settings → Secrets and variables → Actions → Variables**, set `PAUSE_UPDATES=true` during setup. Monitoring continues.
3. Update the security contact in [SECURITY.md](../SECURITY.md). Replace the example owner in [CODEOWNERS](../.github/CODEOWNERS). Review [advisory exceptions](../advisory-reviews.json) and assign each to a maintainer. Subscribe to issue and workflow notifications. Replace the example vendor and plugin names when customising the site, and update the marker in the smoke tests.
4. For default direct publication, enable **Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests**. This combined permission allows approvals too. The workflow only needs to open PRs.
5. Run **Dependency monitor** manually. Resolve missing evidence before unpausing. Choose direct publication or configure managed mode below.

## Managed PR mode

Use this for a solo maintainer who wants enforced checks without needing a second reviewer.

1. Protect `main` with an active ruleset requiring PRs, zero approvals, up-to-date branches and passing `test (true)`, `test (false)`, `archive (true)`, `archive (false)` and `Vendor release age` checks. Block force pushes and deletion. Require code owner approval only if an independent reviewer is available.
2. Enable auto-merge and merge commits. [Register a private GitHub App](https://github.com/settings/apps/new?public=false&webhook_active=false&contents=write&pull_requests=write) under your personal account. For an organisation, replace `ORG` in `https://github.com/organizations/ORG/settings/apps/new?public=false&webhook_active=false&contents=write&pull_requests=write`. Enter a unique name and your repository homepage. Confirm webhooks are off and only **Contents** and **Pull requests** have write access.
3. Install the App on selected repositories only. Give it no ruleset bypass. Generate a private key and store the entire PEM as `UPDATE_APP_KEY` in the `dependency-publication` environment restricted to the `main` branch. Set repository variables `UPDATE_APP_ID` to the numeric App ID and `UPDATE_MODE=pr`.
4. Run **Actions → Verify managed updates** on `main`. It checks token issuance, merge settings and active branch rules without pushing changes. Review environment restrictions and bypasses separately.
5. Test on a disposable copy first. Remove `PAUSE_UPDATES`, run **Nightly update** with an eligible update and confirm the lock-only PR triggers checks. Verify a failing check prevents merging. GitHub templates do not copy these settings.

## Optional content directory

Keep `wp-content` or run `python3 bin/rename-content.py app` in a fresh checkout before installing dependencies. This changes the folder and URL together. Review and commit the changes, including the new public link and hidden `.gitkeep`. Use the chosen path in hosting rules for uploads.

## Local smoke test

Subdirectory multisite is the default. For single-site set `export WP_MULTISITE=false` before setup and keep that value in the site environment. Choose before installation. Changing this value does not migrate an existing database.

Use PHP 8.3 with mysqli, Composer 2.11+, Python 3.11+, Bash, curl, GNU timeout and MySQL or MariaDB with the mysql client.

**The setup script drops and recreates the selected database and uses a public test password.** Check `DB_HOST`, `DB_USER` and `DB_PASSWORD` point to a disposable local server before running it.

```sh
export DB_NAME=wordpress_smoke_test
python3 bin/archives.py
python3 bin/urgent.py guard
composer install
bin/setup-test-site.sh
tests/smoke.sh
```

The development install includes WP-CLI and Query Monitor. A production install excludes both. Open http://localhost:8080 and stop the server with `kill` and the printed PID. Keep the demo plugin until you replace the expected marker in [the smoke tests](../tests/smoke.sh).

## Hosting

Serve only `public/` and allow its three links. Configure subdirectory multisite rewrites. Give PHP write access to uploads only and disable script execution there. Keep private archives, credentials and build inputs out of the served tree.

Set `WP_HOME`, the four `DB_*` values and eight unique keys and salts listed in [wp-config.php](../wp-config.php). For a new network, use `WP_MULTISITE=false` during the initial network installation, then remove that override. Never use the test installer on a live site.

Build from the reviewed lock with `composer install --no-dev --no-interaction` after archive verification. Test database restoration and rollback before enabling deployments.
