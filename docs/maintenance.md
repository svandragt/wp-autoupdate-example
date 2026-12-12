# Maintenance

## Respond to alerts

| What happened | What to do |
| --- | --- |
| Routine checks passed | Confirm your deployment picked up the commit. |
| Failed update | Open the linked Actions run. Review the lock diff and fix the first failure before merging. Resolution failures can leave no PR. |
| Security issue | Confirm the affected site and installed version. Review the security PR or obtain a vendor fix. If no patch exists, assess disabling the affected feature immediately. |
| Missing feed or coverage | Check provider availability and product mapping. Keep the issue open until a complete scan confirms remediation. |
| Major update | Review compatibility and test on staging before merging. |

To pause new resolutions, set `PAUSE_UPDATES=true` in repository Actions variables. Cancel in-flight runs and disable pending auto-merges separately. Keep **Nightly update** enabled for hourly monitoring. Remove the variable to resume.

## Security fixes

High, critical and explicitly flagged exploited findings can qualify immediately. Low and medium fixes wait 24 hours after publication. All candidates still need independent resolution, audit and multisite tests. If a package blocks the batch, compatible fixes can still reach a review PR. Remaining advisories prevent automatic merging.

Direct mode requires a manual security merge. Check the linked run and current base because workflow-token PRs may lack fresh CI. [Managed PR mode](setup.md#managed-pr-mode) requests auto-merge for eligible fixes. Unknown severity, major changes, installer changes and commercial ZIPs require review.

For an urgent manual exception, add a package entry to [emergency.json](../emergency.json) on a review branch. Replace every example value with verified evidence.

```json
{
  "vendor/package": {
    "version": "1.2.3",
    "released": "2025-01-01T12:00:00Z",
    "advisory": "EXAMPLE-123",
    "evidence": "https://example.org/releases/1.2.3"
  }
}
```

Run `python3 bin/urgent.py fix vendor/package` for a public package or use the vendor command below. Run `python3 bin/urgent.py guard` and `composer audit --locked`. Link the advisory and recovery plan in the PR. The exception expires 72 hours after release. Never change the date to extend it.

## Manage plugins

Run `python3 bin/archives.py` before installation or updates. Review and commit both Composer files.

- **Public:** Run `composer require wp-plugin/your-slug` or `composer require wp-theme/your-slug`.
- **Bespoke:** Follow [the example](../packages/acme-example/composer.json) under `packages/`, then run `composer require acme/your-slug:^1.0`.
- **Commercial:** Check licence terms and vendor provenance first. Git retains old ZIPs. Keep licence keys outside Git.

For the first commercial release, follow [the fixture structure](../tests/fixture.py) without running the generator. Add the ZIP under `private/composer-packages/`, an inline Composer package with an exact requirement and an entry in `private/plugins.json`. Generate its lock entry with `composer update vendor/slug --no-install --no-plugins --no-scripts`, then verify the archive.

For replacements, download outside the checkout and run:

```sh
python3 bin/update-plugin.py wpsyntex/polylang-pro ~/Downloads/polylang-pro.zip
python3 bin/archives.py
```

Supply `--released` only with a verified timestamp. Otherwise the vendor check uses the first observed push of that commit. Review the ZIP swap, digest, metadata and lock together. [WP Plugin Verifier](https://github.com/svandragt/wp-plugin-verifier#readme) provides optional additional evidence.

Verify each premium mapping with a known affected release. Set `advisory_slug` and `historical` with its `id` and `version`. If unsupported, use a null slug and subscribe to vendor alerts. An exception in [coverage-exceptions.json](../coverage-exceptions.json) requires a package name, owner, mitigation and future `review_by` date.

The monitor job reports a failure while the original lock is vulnerable, even if a fix PR was created. Check the publication job and confirm the issue closes after merging.

If WP Sec Adv fails, check the historical Query Monitor probe in Actions. An incomplete audit retries once. Publication stays blocked on failure. For persistent provider errors, set the wpsecadv repository URL in composer.json to a trusted [self-hosted mirror](https://github.com/typisttech/wpsecadv#self-host), refresh the lock metadata and rerun the monitor. If Dependabot reports HTTP 403 for WordPress core, check the nightly major-version summary or run `composer --no-plugins --no-scripts outdated --direct --major-only`. Review core upgrades manually until the feed is reachable from Dependabot.
