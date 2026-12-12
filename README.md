# WordPress with automatic Composer updates

This template is a WordPress multisite where Composer installs all code: core, plugins, a theme and your own plugins. A nightly GitHub Actions workflow updates the packages, tests the result and commits it when the tests pass. A bad update goes to a pull request instead of `main`.

## How updates flow

Every public runtime package constraint in `composer.json` uses a caret (`^`), so `composer update` installs minor and patch releases only.

- **Nightly.** At 02:30 UTC, and when you select **Run workflow** for "Nightly update", the workflow runs `composer update`, `composer audit` and the [smoke tests](#run-the-smoke-tests-locally).
- **All checks pass.** The workflow commits the new `composer.lock` to `main`. The commit message lists the changed packages.
- **A check fails.** The workflow pushes the new lock to a branch named `auto-update/<date>-<run id>` and opens a pull request that names the failed step. `main` does not change. The same happens when `main` changes during the run, because the lock was tested against the old `main`. When `composer update` itself fails, there is no new lock, so the run only fails.
- **Major versions.** The nightly run never installs them. Dependabot opens a pull request for each one, checked weekly, and the run summary lists them under "Major updates". Merge the pull request when you are ready.
- **Known vulnerabilities.** `composer audit --locked` checks the lock against the [WP Sec Adv](https://github.com/typisttech/wpsecadv) feed, which republishes Wordfence data. A vulnerable version fails the run. Composer also refuses to install a vulnerable version during `composer update`.
- **Cooldowns.** `composer update` skips versions released fewer than 3 days ago (`policy.cooldown` in `composer.json`), and Dependabot waits 7 days before it opens a pull request for a major version. To install a newer version earlier, such as an urgent fix, add the package to `policy.cooldown.ignore` and run `composer update <package>`. Remove the entry after 3 days. Without it, the next nightly run moves the package back to an older version.
- **Two jobs.** The first job runs Composer and the test site with a read-only token. The second job runs no package code, holds the write token and pushes the lock.
- **Every push and pull request.** The "Test" workflow runs the same audit and smoke tests on the committed lock. Commits that the nightly workflow pushes do not start it, because GitHub does not start workflows from pushes made with the workflow token. The nightly run has already run the same checks. The pull request for a failed update gets no "Test" run either, for the same reason.

Dependabot also opens pull requests that update the pinned versions of the GitHub Actions.

One advisory is ignored in `composer.json`: it affects every WordPress version and has no fix. Remove the `policy.advisories.ignore-id` entry once core is patched. Composer 2.11 or later reads the `policy` settings.

## Lock down file changes

`wp-config.php` sets `DISALLOW_FILE_MODS` and `AUTOMATIC_UPDATER_DISABLED`. WordPress cannot update itself, install or update plugins and themes, or edit files. Composer and git are the only way code changes.

On the server, let the web server user write only to `wp-content/uploads`, and let a separate deploy user own the code.

## Start a new site from this template

1. Select **Use this template** and create a private repository.
2. In the new repository, go to **Settings > Actions > General > Workflow permissions** and select **Allow GitHub Actions to create and approve pull requests**. A new repository has this off, and the nightly workflow needs it to open the pull request for a failed update.
3. Replace `acme` in `composer.json` and in `packages/acme-example` with your own vendor name.
4. Set the environment variables that `wp-config.php` reads: `WP_HOME`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` and the eight keys and salts (`AUTH_KEY` and so on). WordPress refuses to start without the keys, unless `WP_ENVIRONMENT_TYPE` is `local`. After you install the network, also set `WP_MULTISITE=1`.

## Add a plugin from wordpress.org

```sh
composer require wp-plugin/<slug>
```

Commit `composer.json` and `composer.lock`. Composer installs the plugin into `wp-content/plugins/`. The test site activates every installed plugin for the network, so the smoke tests cover the new plugin. The same command with `wp-theme/<slug>` adds a theme. The packages come from [WP Packages](https://wp-packages.org/), which mirrors the wordpress.org directory.

## Add a bespoke plugin

1. Create `packages/<name>/composer.json` with `"name": "acme/<name>"`, `"type": "wordpress-plugin"` and a `"version"`.
2. Add the plugin's main PHP file next to it.
3. Run `composer require acme/<name>:^1.0`.

Composer links the directory into `wp-content/plugins/<name>`, so you edit the plugin in `packages/`.

## Run the smoke tests locally

You need PHP 8.3, Composer 2.11 or later, and a MySQL or MariaDB server with its `mysql` client.

```sh
composer install
bin/setup-test-site.sh
tests/smoke.sh
```

The setup script drops and recreates the database, installs a multisite with one subsite, and starts `php -S` on `http://localhost:8080`. It prints the server's process ID, which you pass to `kill` when you finish. Set `WP_HOME` to use another address and `DB_HOST`, `DB_USER`, `DB_PASSWORD` and `DB_NAME` to use another database. The defaults are `127.0.0.1`, `root`, an empty password and `wordpress`.

The smoke tests request the main site, the subsite, a page, the login form and the REST API. Each must return HTTP 200 and contain an expected string. The tests also fail when `wp-content/debug.log` contains a PHP fatal error or parse error.

## Limits

- The smoke tests catch fatal errors and white screens. They do not catch layout problems or JavaScript errors.
- The repository has no deploy step. The example stops at a green `main`. The web server also needs the multisite rewrite rules, which `bin/router.php` shows for the test server.
- The cooldown relies on the publication time that Packagist and WP Packages report. WP Packages dates a version when it first sees it, so a later change to an existing wordpress.org release does not restart the cooldown.
- The cooldown also delays security fixes. When the locked version has a known vulnerability and the fixed version is inside the cooldown, `composer update` fails until the cooldown ends or you ignore the package as described above.
- Many plugins ignore semantic versioning, so a caret constraint can hold back a security fix that ships in a new major version. The audit catches this only when the vulnerability is known.
- GitHub disables scheduled workflows after 60 days without repository activity. Nightly commits count as activity only while updates keep arriving.

## Dependency monitoring

The monitor checks the committed lock every six hours and before nightly updates. Its separate reporting job needs Issues enabled and issues write permission. A finding on main stays open until a complete recheck clears it. Findings describe Git state only. Review the run summary for ignored advisories. Each ignore needs a reason in Composer and an owner and future review date in advisory-reviews.json. Reassess applicability before extending that date. An overdue review blocks candidate acceptance. Resolution failures use a dry run without plugins. Check Actions notifications for infrastructure errors that prevent reporting.

## Private ZIP packages

Point the virtual host at `public/` only. Follow its three trusted links to the front controller, WordPress and content. Never expose the checkout itself. Deny PHP execution in uploads and exclude private/, tests/, repository metadata and build inputs from the runtime release. Keep licences outside Git. Check redistribution rights before pushing an archive. Old versions persist in Git history.

Run `python3 bin/archives.py` before any Composer install or update. Use Python 3.11 or later. See tests/fixture.py for an original plugin packaged in an isolated CI checkout. The starter site contains no paid dependency. Each inline wordpress-plugin package needs an exact requirement, a versioned local ZIP, and a matching entry in private/plugins.json. A digest detects replacement after review. Verify provenance against the vendor separately.

## Replacing a vendor archive

From the repository root with a clean tree, download the release outside the checkout. Confirm its signature or vendor checksum when supplied. Run e.g.

```sh
python3 bin/update-plugin.py wpsyntex/polylang-pro ~/Downloads/polylang-pro.zip
```

You can supply a verified release timestamp using `--released 2026-01-01T12:00:00Z`. Only numeric, increasing versions with a single matching top-level directory are supported. The helper resolves in a temporary copy and rejects unrelated package changes. Review the old and new ZIP paths, inventory, composer.json and lock together. The PR summary counts file changes without printing vendor code. Require a human reviewer for vendor updates. A matching digest alone says nothing about publisher authenticity.
