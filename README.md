# WordPress starter with tested updates

Attackers and defenders both use [AI to find software vulnerabilities](https://cloud.google.com/blog/topics/threat-intelligence/ai-vulnerability-exploitation-initial-access). Keeping WordPress up to date can feel like a chore, especially when you need to check that each update still works with your plugins and themes.

This starter takes care of the repetitive work. It checks for known vulnerabilities hourly and tests routine updates nightly, so you can focus on changes that need your judgement.

Start with a subdirectory multisite or set `WP_MULTISITE=false` for a single site. Composer manages WordPress, themes, local plugins and commercial ZIPs. GitHub Actions tests updates on fresh and existing installations in both modes. WordPress cannot install updates or edit code through the dashboard.

**Automation stops at `main`.** Connect your own deployment, backups and monitoring before relying on this for a live site.

## Start here

1. Use this template to create a private repository.
2. Follow [Setup](docs/setup.md) to configure GitHub, test locally and prepare hosting.
3. See [Maintenance](docs/maintenance.md) to add plugins, investigate alerts or pause updates.

## What happens automatically?

| When (UTC) | Action |
| --- | --- |
| Hourly at :17 | Check the committed lock for vulnerabilities and try eligible fixes. |
| Nightly at 02:30 | Resolve routine updates after a 72-hour cooldown. Active security findings take priority. |
| Weekly | Dependabot checks major Composer releases and GitHub Actions updates. |

Routine updates must pass policy checks, fresh installs, upgrades and smoke tests in both modes. By default, successful routine changes go directly to `main`. **Security fixes open review PRs by default.** [Managed PR mode](docs/setup.md#managed-pr-mode) is recommended for business sites and can auto-merge eligible fixes after required checks pass.

Review major versions and vendor ZIPs yourself. Check **Issues** for unresolved findings and **Actions** for failed or missing runs. A clean audit covers only known advisories from available sources.

## Features

### Dependency management

- **Reproducible installs** — Composer locks WordPress core, plugins and themes so each environment installs the same versions.
- **Tested automatic updates** — Routine nightly updates reach `main` automatically once policy checks and WordPress tests pass.
- **Commercial plugin ZIPs** — Commit a vendor archive and let Composer unpack it without tracking every plugin file in Git.
- **Major version review** — Dependabot opens pull requests for major Composer upgrades and GitHub Actions updates.
- **Managed pull requests** — Optionally route updates through protected branches and auto-merge eligible changes after required checks pass.

### Security and reliability

- **Security-aware cooldowns** — Routine releases wait 72 hours, while fixes for high, critical or actively exploited vulnerabilities can qualify immediately.
- **Hourly vulnerability checks** — GitHub Actions checks locked versions against known advisories and tracks unresolved findings in GitHub Issues.
- **Targeted security fixes** — Compatible fixes can reach review even when another vulnerable package blocks the full update.
- **Advisory feed checks** — A known vulnerable release helps detect missing advisory data, and incomplete audits block publication.
- **Commercial plugin checks** — Archive verification and release age checks help flag unexpected ZIP changes and premature updates.
- **WordPress smoke tests** — Fresh installs and upgrades exercise the homepage, login, REST API and multisite subsite, with checks for PHP fatal errors.
- **Update pause** — Pause new update attempts during a change freeze while hourly vulnerability checks continue.

### WordPress architecture

- **Multisite by default** — Start with a subdirectory network or set `WP_MULTISITE=false` for a single site.
- **Bespoke plugins** — Keep custom plugins alongside the site in `packages/` and install them through Composer.
- **Dashboard restrictions** — WordPress disables built-in code editors and installers so the web server can run without write access to application code.
- **Separate public directory** — Serving only `public/` keeps private plugin archives and Composer files outside the web root.

## Built on

- **[WordPress](https://wordpress.org/)** — The content management system at the heart of the template.
- **[Composer](https://getcomposer.org/)** — Dependency management, reproducible installs and release cooldowns.
- **[Roots](https://roots.io/)** — Composer packages for WordPress core and its installer.
- **[WP Packages](https://wp-packages.org/)** — Composer packages for WordPress.org plugins and themes.
- **[WP Sec Adv](https://github.com/typisttech/wpsecadv)** — WordPress vulnerability advisories for Composer.
- **[WP-CLI](https://wp-cli.org/)** — Automated WordPress installation and upgrade testing.
- **[GitHub Actions](https://github.com/features/actions)** — Scheduled updates and automated testing.
- **[Dependabot](https://github.com/dependabot)** — Major Composer upgrades and GitHub Actions updates.

## Security

[Report a vulnerability privately](SECURITY.md).

## Licence

This template and its example plugins are licensed under the [GNU General Public License v2.0 or later](LICENSE). Third-party packages retain their own licences.
