# WordPress with automatic Composer updates

This template is a WordPress multisite where Composer installs all code: core, plugins, a theme and your own plugins. A nightly GitHub Actions workflow updates the packages, tests the result and commits it when the tests pass. A failed test with a changed lock opens a review PR. Check Actions for failures without a candidate lock.

## How updates flow

The starter site uses caret constraints for direct public dependencies. Resolution can also change transitive dependencies or downgrade packages. Commercial plugins use exact versions.

- **Nightly.** At 02:30 UTC, and when you select **Run workflow** for "Nightly update", the workflow runs `python3 bin/urgent.py update`, `composer audit` and the [smoke tests](#run-the-smoke-tests-locally).
- **All checks pass.** The workflow commits the new `composer.lock` to `main`. The commit message lists the changed packages.
- **A check fails.** The workflow pushes the new lock to a branch named `auto-update/<date>-<run id>` and opens a pull request that names the failed step. `main` does not change. The same happens when `main` changes during the run, because the lock was tested against the old `main`. If resolution fails without a new lock, check the independent monitor and the workflow log.
- **Major versions.** Major releases outside the direct constraints require review. Dependabot opens a pull request for each one, checked weekly, and the run summary lists them under "Major updates". Merge the pull request when you are ready.
- **Known vulnerabilities.** `composer audit --locked` checks the lock against the [WP Sec Adv](https://github.com/typisttech/wpsecadv) feed, which republishes Wordfence data. A vulnerable version fails the run. Composer also refuses to install a vulnerable version during `composer update`.
- **Cooldowns.** `composer update` skips versions released fewer than 3 days ago (`policy.cooldown` in `composer.json`), and Dependabot waits 7 days before it opens a pull request for a major version. Use the temporary security exception procedure below for urgent releases.
- **Separate permissions.** The monitor runs first. The update job runs Composer and the test site with a read-only token. The landing job runs no package code, holds the write token and pushes the lock.
- **Every push and pull request.** The "Test" workflow runs the same audit and smoke tests on the committed lock. Commits that the nightly workflow pushes do not start it, because GitHub does not start workflows from pushes made with the workflow token. The nightly run has already run the same checks. The pull request for a failed update gets no "Test" run either, for the same reason.

Dependabot also opens pull requests that update the pinned versions of the GitHub Actions.

One advisory is ignored in `composer.json`: it affects every WordPress version and has no fix. Remove the `policy.advisories.ignore-id` entry once core is patched. Composer 2.11 or later reads the `policy` settings.

## Lock down file changes

`wp-config.php` sets `DISALLOW_FILE_MODS` and `AUTOMATIC_UPDATER_DISABLED`. WordPress cannot update itself, install or update plugins and themes, or edit files. Composer and git are the only way code changes.

On the server, let the web server user write only to `wp-content/uploads`, and let a separate deploy user own the code.

## Start a new site from this template

1. Select **Use this template** and create a private repository.
2. In the new repository, go to **Settings > Actions > General > Workflow permissions** and select **Allow GitHub Actions to create and approve pull requests**. A new repository has this off, and the nightly workflow needs it to open the pull request for a failed update.
3. Enable Issues and Actions. Check the owners and dates in `advisory-reviews.json` and configure the [review controls](#review-controls).
4. Point the web server at `public/` and allow its three links. Keep the checkout root outside the served tree.
5. Keep the demo plugin or update the expected marker in `tests/smoke.sh` when replacing it. Regenerate and commit the lock after changing package names.
6. Set the environment variables that `wp-config.php` reads: `WP_HOME`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` and the eight keys and salts (`AUTH_KEY` and so on). WordPress refuses to start without the keys, unless `WP_ENVIRONMENT_TYPE` is `local`. After you install the network, also set `WP_MULTISITE=1`.

## Add a plugin from wordpress.org

```sh
python3 bin/archives.py
composer require wp-plugin/your-plugin-slug
```

Commit `composer.json` and `composer.lock`. Composer installs the plugin into `wp-content/plugins/`. The test site activates every installed plugin for the network, so the smoke tests cover the new plugin. The same command with `wp-theme/<slug>` adds a theme. The packages come from [WP Packages](https://wp-packages.org/), which mirrors the wordpress.org directory.

## Add a bespoke plugin

1. Create `packages/<name>/composer.json` with `"name": "acme/<name>"`, `"type": "wordpress-plugin"` and a `"version"`.
2. Add the plugin's main PHP file next to it.
3. Run `python3 bin/archives.py`, then `composer require acme/your-plugin-slug:^1.0` using your package name.

Composer links the directory into `wp-content/plugins/<name>`, so you edit the plugin in `packages/`.

## Run the smoke tests locally

**Use a disposable database. The setup script resets it.** You need PHP 8.3 with mysqli, Python 3.11+, Composer 2.11+, Bash, curl, GNU timeout and a MySQL or MariaDB server with its `mysql` client.

```sh
export DB_NAME=wordpress_smoke_test
python3 bin/archives.py
python3 bin/urgent.py guard
composer install
bin/setup-test-site.sh
tests/smoke.sh
```

The setup script drops and recreates the database, installs a multisite with one subsite, and starts `php -S` on `http://localhost:8080`. It prints the server's process ID, which you pass to `kill` when you finish. Set `WP_HOME` to use another address and `DB_HOST`, `DB_USER`, `DB_PASSWORD` and `DB_NAME` to use another database. The defaults are `127.0.0.1`, `root`, an empty password and `wordpress`.

The smoke tests request the main site, the subsite, a page, the login form and the REST API. Each must return HTTP 200 and contain an expected string. The tests require HTTP 403 or 404 for private fixture and lock paths on both sites. They also fail when `wp-content/debug.log` contains a PHP fatal error or parse error.

## Limits

- The smoke tests catch fatal errors and white screens. They do not catch layout problems or JavaScript errors.
- The repository has no deploy step. The example stops at a green `main`. The web server also needs the multisite rewrite rules, which `bin/router.php` shows for the test server.
- The cooldown relies on the publication time that Packagist and WP Packages report. WP Packages dates a version when it first sees it, so a later change to an existing wordpress.org release does not restart the cooldown.
- The cooldown also delays security fixes. When the locked version has a known vulnerability and the fixed version is inside the cooldown, `composer update` fails until the cooldown ends or a maintainer prepares a targeted fix as described below.
- Many plugins ignore semantic versioning, so a caret constraint can hold back a security fix that ships in a new major version. The audit catches this only when the vulnerability is known.
- Monitor scheduled runs independently. If Actions stops running, the repository cannot report its own missed checks.

## Dependency monitoring

The monitor checks the committed lock at minute 17 each hour through the Nightly update workflow and before routine updates. A failed monitor run still allows the nightly job to try resolving a fix. The candidate must pass its own checks. Its separate reporting job needs Issues enabled and issues write permission. A finding on main stays open until a complete recheck clears it. Findings describe Git state only. Review the run summary for ignored advisories. Each ignore needs a reason in Composer and an owner and future review date in advisory-reviews.json. Reassess applicability before extending that date. An overdue review blocks candidate acceptance. Resolution failures use a dry run without plugins. Check Actions notifications for infrastructure errors that prevent reporting.

## Private ZIP packages

Point the virtual host at `public/` only. Follow its three trusted links to the front controller, WordPress and content. Never expose the checkout itself. Deny PHP execution in uploads and exclude private/, tests/, repository metadata and build inputs from the runtime release. Keep licences outside Git. Check redistribution rights before pushing an archive. Old versions persist in Git history.

Run `python3 bin/archives.py` before any Composer install or update. Use Python 3.11 or later. See tests/fixture.py for an original plugin packaged in an isolated CI checkout. The starter site contains no paid dependency. Each inline wordpress-plugin package needs an exact requirement, a versioned local ZIP, and a matching entry in private/plugins.json. A digest detects replacement after review. Verify provenance against the vendor separately.

### First installation

The replacement command needs an existing package. Follow the structure in [the fixture generator](tests/fixture.py) for the first release. Only run the generator in disposable tests.

1. Put the vendor ZIP in `private/composer-packages/<slug>-<version>.zip`. Confirm its source and calculate its SHA-256.
2. Add an inline package repository and an exact requirement to `composer.json`. Use the slug as the package name after the vendor prefix. Set the ZIP URL relative to the project root, including the leading `./`.
3. Add the matching key in `private/plugins.json` with `slug`, `entry` (relative to the plugin directory), `plugin_name`, `vendor`, `sha256` and `advisory_slug`. See [premium monitoring](#premium-monitoring).
4. Generate the first lock entry with `composer update vendor/slug --no-install --no-plugins --no-scripts` using the actual package name. Run `python3 bin/archives.py` before installing. Confirm the ZIP is staged alongside the metadata and lock.

## Replacing a vendor archive

From the repository root with a clean tree, download the release outside the checkout. Confirm its signature or vendor checksum when supplied. Run e.g.

```sh
python3 bin/update-plugin.py wpsyntex/polylang-pro ~/Downloads/polylang-pro.zip
```

You can supply a verified release timestamp using `--released 2026-01-01T12:00:00Z`. Only numeric, increasing versions with a single matching top-level directory are supported. The helper resolves in a temporary copy and rejects unrelated package changes. Review the old and new ZIP paths, inventory, composer.json and lock together. The PR summary counts file changes without printing vendor code. Require a human reviewer for vendor updates. A matching digest alone says nothing about publisher authenticity.

## Premium monitoring

Set `advisory_slug` in each inventory entry only after matching the vendor and product. Include a historical vulnerable version and its WP Sec Adv ID. For example, this mapping is for Gravity Forms only.

```json
{
  "advisory_slug": "gravityforms",
  "historical": {
    "version": "2.9.0",
    "id": "WPSECADV/WF/03623f00-2c3c-4590-92fe-a5eaac15b944/gravityforms"
  }
}
```

Composer evaluates that known exposure and the installed version in separate temporary locks. This checks that the mapping works, without guaranteeing comprehensive coverage. If coverage is unknown, set `advisory_slug` to null, subscribe to vendor notices and expect an open monitoring issue. The monitor reports incomplete coverage even when the regular Composer audit passes. A configured mapping that stops working fails candidate checks. No vendor credentials are required. For production consider hosting WP Sec Adv yourself. Dependabot may receive HTTP 403 from the public service even when Actions can reach it.

## Automatic security updates

An hourly audit opens or updates issues. If active Composer advisories exist, both the hourly and nightly resolver prioritise those packages. With no findings, only the 02:30 UTC or manually dispatched run performs routine maintenance. Scheduled runs may be delayed. Set PAUSE_UPDATES=true to monitor only.

| Finding | Earliest eligible update |
| --- | --- |
| High, critical or explicitly exploited | Next successful scan and tests |
| Low or medium | 24 hours after publication |
| No recognised advisory | Normal 72-hour policy |
| Unknown severity, vendor ZIP, installer, incompatible major or unavailable fix | Human review |

The resolver previews metadata without installing or running dependencies. It selects the lowest compatible newer version in the same major, checks release age, then resolves exactly those versions with a temporary Composer home. No permanent exception is written. A second runner repeats resolution and compares the whole lock. An incomplete audit, additional package movement or changed origin blocks unattended publication. Multiple affected packages are resolved together, so one blocked fix can delay others. Exploitation priority requires an explicit boolean in the advisory data. No separate exploitation intelligence feed is connected.

In default direct mode, security changes always go to a review PR. A workflow-token PR may not trigger additional CI. Inspect the linked workflow and recheck the current base before manual merge. Only the configured, protected **pr** mode requests auto-merge after successful checks. Each source commit gets one security branch. Review existing PRs after a failed run or if new evidence arrives. The original issue provides the audit trail and closes on a clean main scan. Configure GitHub notifications for these issues. No deployment is triggered here.

If no safe candidate is available, use the manual procedure below. Record the site, author, advisory, mitigation, and recovery plan in the PR. Keep required checks enabled.

## Urgent updates

1. Confirm the applicable advisory and the smallest suitable fixed version with the vendor. If no fix exists, leave the issue open and assess mitigation. For a major release, review the required constraint change separately.
2. On a review branch, add an entry to `emergency.json` as below. Use the actual publication timestamp, advisory ID and evidence link. The example is deliberately expired.
3. Run `python3 bin/archives.py`, then `python3 bin/urgent.py fix example/package` for a public dependency. For a vendor ZIP use the replacement command with the same verified release time instead. Inspect the lock diff, run `python3 bin/urgent.py guard`, install from the lock and run `composer audit --locked`. Open a PR linking the finding. Require explicit review of the advisory, archive provenance, release time, tests and any transitive changes.
4. The temporary Composer home permits only that package version for the first 72 hours after release. The nightly guard prevents replacing the emergency version while active. The exception expires automatically even if the record remains for review. Use the wrapper for full updates during that interval. Keep private registry credentials in COMPOSER_AUTH if needed.

```json
{
  "example/package": {
    "version": "1.2.3",
    "released": "2025-01-01T12:00:00Z",
    "advisory": "EXAMPLE-123",
    "evidence": "https://example.org/releases/1.2.3"
  }
}
```

## Review controls

After the workflows land on the default branch, require the `test`, `archive` and `Vendor release age` checks and human review for vendor and exception changes. Verify availability in your GitHub plan. Without enforced rules these checks are advisory. A blanket requirement for PRs also blocks direct nightly commits unless you configure a narrowly scoped automation bypass or accept the PR fallback. Never grant an updater permission to approve its own changes.

The age workflow runs only trusted default-branch code. It reads PR metadata via the API. Reviewers must verify any package timestamp. Without one it uses the first GitHub push workflow timestamp for that commit, conservatively restarting the wait on a new head. A scheduled recheck runs every six hours. Fork commits without a push timestamp need a verified release date. For a release still cooling, omit the inline time until eligible or wait before resolving. Never falsify a date to satisfy Composer.

## Hardened publication rollout

Resolution uses no scripts, plugins or installation. Separate runners validate and install the same hashed lock. Fresh and upgraded multisite checks use production dependencies with separate WP-CLI tooling. Only the publication runner can write. Origin changes, installer changes, non-routine versions and package additions/removals require review. A baseline advisory permits resolution. Missing evidence holds publication even if the candidate seems clean. The monitor records observation time, not the upstream feed generation time. For explicitly unsupported premium plugins only, coverage-exceptions.json accepts a package-keyed object with owner, mitigation and ISO review_by date. Outages on configured feeds cannot use that exception.

Default direct mode preserves the original workflow. For stricter rollout in a private template copy:

1. Replace the example CODEOWNERS entry with independent maintainers. Protect main against direct pushes, deletion and force updates. Require up-to-date PRs, code owner approval and the test, archive and Vendor release age checks. Confirm lock-only PRs are exempt from ownership only. Do not require a blanket approval for every PR if routine updates must merge unattended.
2. Enable auto-merge. Restrict the dependency-publication environment to main. Install a dedicated GitHub App only here with contents and pull requests write permissions. Store UPDATE_APP_ID as a variable and UPDATE_APP_KEY as an environment secret. Give the app no rules bypass. Its PRs must trigger CI.
3. Set repository variable UPDATE_MODE to pr only after verifying enforcement. Test routine and sensitive updates in a disposable copy. Verify a new base invalidates stale checks. A broken update opens a review PR without auto-merge. An unprotected branch is unsafe because merge requests can complete immediately.
4. Set repository variable PAUSE_UPDATES=true to pause new resolutions while keeping the hourly monitor active. Cancel in-flight publication separately. Review open auto-merge requests before reverting configuration. Preserve protection even if that means manual merges. Repeat this setup per site.

Run tests/publication.sh for temporary local Git tests with a simulated GitHub API.

## Independent release checks

For optional ZIP evidence run `python3 bin/verify-vendors.py /trusted/bin/wp-plugin-verify --registry`. Omit the flag for offline analysis. This adapter reports results only and never uploads archives.

Build from a clean disposable checkout with verified archives and a production Composer install. Run `python3 bin/release.py build /trusted/release.json` once. The Release inventory workflow does this for main pushes and manual runs. Direct pushes with the workflow token suppress push workflows, so dispatch the inventory explicitly for those commits before deployment. Preserve the exact build and manifest together outside the web process. Do not rebuild dependencies on the target.

Run a trusted external copy of `release.py check /trusted/release.json --root /srv/site/current` as a restricted system account and retain the JSON report outside the site. Never trust a checker or reference manifest supplied by the target. The comparison includes code, lock and symlink targets. It excludes .git, private and tests directories and ordinary upload/cache data. Executable or hidden files and selected script extensions in those mutable paths still count. Enforce no execution there independently. External links fail closed. Keep mutable logs outside the release. Restore a previous verified tree only with a compatible database backup. This template does not deploy or restore live databases.
