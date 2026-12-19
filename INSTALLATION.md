# Isolated installation and upgrade

[العربية](INSTALLATION_AR.md) · [Architecture](ARCHITECTURE.md)

Use an isolated v16 Bench with Python 3.14, MariaDB, Redis, Frappe, ERPNext and Healthcare. Keep the database, cache, browser, file store and credentials separate from clinical sites. Bind to loopback. Disable outbound workers, mail, telemetry and third-party integrations. Use generated data only. Review licenses and local retention arrangements.

1. Acquire the tagged source and dependencies before offline operation. Preserve existing changes. Run these commands in the dedicated bench. The optional viewer installation belongs only in a compatible isolated environment.
2. For a fresh site install ERPNext and Healthcare first. Complete setup with a synthetic company, UAE time zone and fictitious accounts. For an upgrade verify a restorable backup first, review existing DocShares and omit install-app.

```sh
SITE=riayati-demo.localhost
bench get-app --branch v0.5.0 https://github.com/nagigithup/riayati_integration.git
bench --site "$SITE" backup --with-files
bench --site "$SITE" install-app riayati_integration
bench --site "$SITE" migrate
bench build --app riayati_integration
bench --site "$SITE" clear-cache
bench --site "$SITE" list-apps
```

If the checkout already exists, use the reviewed tag in that checkout instead of fetching the app again. Migration affects every installed app on that site. Preserve the database, files and private configuration together. For rollback restore the saved checkout, database and files in another isolated environment before retiring the failed copy.

3. Verify 17 DocTypes and disabled switches. Create an example facility with a synthetic company, unique authority and SIM- license. Add a named Manager and explicit grant. Set up the ordinary review separately as needed.
4. Follow [ADT configuration](HL7.md) and [clinical provisioning](CLINICAL.md). The viewer uses the optional extra. With a compatible dedicated environment run `env/bin/python -m pip install -e 'apps/riayati_integration[viewer]'` and verify dependency resolution. Restart the dedicated processes. Follow the [viewer configuration](VIEWER.md).
5. [Restrict demo reset](DEMO.md#restricting-reset) and run the first six-message batch via the administrative console as the named operator using `riayati_integration.hl7.service.reset_demo(facility, 0)` in a new transaction, then commit. Alternatively use Reset Demo from the Message Monitor. The [Demo Center](DEMO.md) requires that first run.
6. Validate login, role and patient scope, review generated examples and confirm the absence of external traffic. Never transfer the site's flags, bindings, files, signing material or databases to a clinical system.
