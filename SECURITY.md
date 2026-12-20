# Security boundaries

[العربية](SECURITY_AR.md) · [Viewer threat boundaries](VIEWER.md) · [Architecture](ARCHITECTURE.md)

Keep the training binding and presenter account private. Never trust the temporary local certificate outside its generating process. Do not cache, log or share viewer sessions. Reset Demo retains every historical run. Remove the isolated environment under an agreed retention policy when the exercise ends.

Version 0.5.1 is for isolated offline simulation. Use synthetic data only. Isolate mail, integrations, telemetry, workers and backups independently. The app contains no transport. Keep identifiers, evidence references, small cohorts, logs and backups private.

## Simulation

The queue is database-only. Require a disposable local test site, explicit site flag, administrator switch, synthetic facility, enabled profile and facility Manager grant. No real patient identifiers, raw input messages, endpoint names or credentials belong in this feature. Demo fixtures have a separate switch. Restrict configuration and session access even in development. Switching off simulation blocks the service and previews. Historical metadata remains subject to document grants. See the [offline boundaries](HL7.md).

Use site-specific flags and loopback-only services. A site name or flag cannot attest to the physical isolation of a machine. Never mark a production or clinical site as an isolated test system. Either production_site or is_production blocks simulation when set. The [demo reset](DEMO.md) checks the exact local site, operator, facility, grant, switches and expected series. Reset appends a new run. Protect previous history and control disk growth locally.

## Optional providers

Install only reviewed server-side hooks. Require a single provider that enforces the original chart permissions for every visit. Access to this app cannot replace practitioner assignment. Keep narrative, previous visits and raw provider errors out of review results. Access decisions use opaque record references. A denied provider read records no patient, encounter or chart contents. Confirmed numbering mappings never authorize transmission.

## Authorization

- Require a named system user, suitable Riayati role and active facility grant for review. Keep the provisioning role and the Frappe Administrator account tightly restricted. Review grants on each change in responsibility.
- Manager access includes raw integration identifiers within the granted facility. Aggregate access may include patients without individual source-document access. Small populations can be identifiable. Authorize reviewers accordingly.
- Native Healthcare permissions remain independent. The app guards its own queries, forms, reports, links and entry points. Review native roles, exports, custom permissions, scripts, integrations and any legacy cached reports separately. Use separate sites for organizations requiring tenant isolation.
- The review switch leaves document access in place. Revoke grants to remove facility access. Existing shares block upgrade. Ordinary document sharing and direct attachments are denied for Riayati records. Use only opaque references to protected archives.
- Trusted server code, database owners and infrastructure administrators can bypass Frappe permissions. Never expose unrestricted database access or generic server scripting to reviewers. A dental adapter runs trusted local code and must check the original source permissions itself.

## Audit

Application permission decisions include actor, time, operation, result, resource type and, where available and permitted, opaque facility and record keys. List events can span several grants. Denied events omit target identifiers. Changed records include field names only. Record no clinical payloads, patient names, MRNs, raw credentials, file URLs or narrative in logs.

Repeated checks for the same target are coalesced per request. The request hook writes decisions through a separate MariaDB connection so a rollback can leave a denial trail. Changes are recorded with the document transaction. Independent decision rows may remain after a rolled-back fixture. Audit rows and identity history are server-created, with no ordinary edit or delete path. Consent and assignments are append-only.

This is application-level logging. It cannot ensure delivery on process or database failure, independently detect administrator tampering, or cover arbitrary SQL, framework logs and unrelated apps. Establish monitored storage, retention, access review, backup recovery and incident handling before any operational use. See [requirements 01–04](REQUIREMENTS.md).

Report security concerns privately to the repository owner using GitHub private vulnerability reporting when available. Otherwise request a private contact method without posting details publicly. Provide affected versions and a minimal synthetic reproduction. Never send real identifiers, credentials, logs, databases or private configuration.

## Clinical training

The [separate clinical gate](CLINICAL.md) is for a disposable, newly populated training site. Only the named practitioner with a Manager grant can reconstruct the pinned examples. Clinical roles in the host system have their own permissions. Never add clinical roles to an existing user for a demonstration on a shared clinical site. The binding, identity, clinical fixtures and local visit policy belong solely in the isolated installation.

Training handoffs require the isolated site, named accounts and current facility authorization. Keep handoff codes and credentials off the projector. See [training boundaries](INTERACTIVE_SETUP.md).
