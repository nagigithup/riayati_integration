# Contributing

Use a feature branch based on `version-16`. Keep this package independent of site-specific apps. Limit changes to local readiness checks. Include tests and update the Arabic catalog and both readmes when changing user-facing behavior.

## Run the checks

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
```

The runner creates synthetic fixtures, blocks non-loopback socket connections during the test run, suppresses email and queued jobs, and rolls back each case. Keep the site disposable even with rollback. Verify the Desk workspace, settings and report as both roles. Check the disabled state before enabling local review.

Use only synthetic examples in issues, tests and pull requests. Exclude dumps, screenshots of real systems, credentials, external specifications and proprietary terminology. Submit original or appropriately licensed code under the repository's MIT license. Describe the change, its effect on permissions and report scope, and the checks performed.
