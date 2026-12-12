# WordPress starter with tested updates

Start with a subdirectory multisite or set `WP_MULTISITE=false` for a single site. Composer manages WordPress, themes, local plugins and commercial ZIPs. GitHub Actions tests updates on disposable single-site and multisite installations. WordPress cannot install updates or edit code through the dashboard.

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
