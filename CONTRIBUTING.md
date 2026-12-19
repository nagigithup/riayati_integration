# Contributing

Use a feature branch based on `version-16`. Keep this package independent of site-specific apps. Limit changes to local readiness checks. Include tests and update the Arabic catalog and both readmes when changing user-facing behavior.

## Acceptance checklist

Run integration checks on a disposable, isolated synthetic site. Use this checklist to plan additional manual and operational checks.

1. Exercise clean install and 0.1.0 upgrade, including a pre-existing share, retained identifiers, disabled review, old report measures and local preview. Verify source records and unrelated apps remain unchanged.
2. Use two facilities in one Company and a third in another. Cover unassigned encounters, existing mappings, assignment conflicts, grant expiry, revocation, user disablement, mixed roles and direct facility substitution across forms, lists, selectors, REST, reports and server operations.
3. Review grants, refusals, withdrawals, future decisions, inclusive expiry, representation, missing evidence, purpose and scope changes. Verify history ordering, prevention of edits and audit outcomes after success and rollback. Inspect logs for sensitive values and simulate unavailable logging.
4. Cover local digits, duplicate groups, unknown nationality, newborn maternal links, visitors, emergency exceptions, corrections and externally recorded merge decisions. Confirm no patient write or automatic merge.
5. Exercise all twelve checks with absent, inaccessible and conflicting evidence. Cover code rights, effective dates, expired and overlapping editions, explicit absence and every severity. Compare dashboard denominators to independently counted fixtures.
6. Use a synthetic dental stub with primary and permanent teeth, multiple surfaces, cancellations, wrong facility and adapter failures. Repeat without any adapter. Confirm no network calls or payload logging.
7. Review English and Arabic, RTL, desktop and narrow widths, empty states, date boundaries, links and drill-down permissions. Measure query volume and response time on increasing synthetic cohorts.

## Automated checks

Use Python 3.14. From the repository root run the offline tests and, if installed, Ruff.

```sh
python -m unittest discover -s tests -v
ruff check .
ruff format --check .
```

For integration tests, use a disposable local MariaDB site with testing already enabled, setup completed in English, two synthetic companies, the Other gender and all three dependencies plus this app installed. Do not enable tests on a production site. From the bench root run the following with your disposable site name.

```sh
cd sites
../env/bin/python ../apps/riayati_integration/tests/integration.py riayati-qa.localhost -v
../env/bin/python ../apps/riayati_integration/tests/phase2.py riayati-qa.localhost -v
```

The runner creates synthetic fixtures, blocks non-loopback socket connections during the test run, suppresses email and queued jobs, and rolls back each case. Keep the site disposable even with rollback. Independent audit decisions can survive rollback. Verify the workspace, settings and reports for all three roles. Check the disabled state before enabling local review.

Use only synthetic examples in issues, tests and pull requests. Exclude dumps, screenshots of real systems, credentials, external specifications and proprietary terminology. Submit original or appropriately licensed code under the repository's MIT license. Describe the change, its effect on permissions and report scope, and the checks performed.
