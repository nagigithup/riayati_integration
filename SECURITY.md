# Security

Version 0.1.0 is experimental and intended for isolated local testing with synthetic data. Do not use it for real patients, live credentials, clinical decisions or submissions.

- Managers are trusted site-wide. Raw identifiers are stored in the local database. Protect files, logs and backups.
- Reviewers see counts for the configured facility. Small groups may reveal information. Treat counts and facility references as sensitive.
- Turning off review stops the report and preview. It leaves existing documents and manager access in place.
- The application has no outbound transport. Independently isolate mail, notifications, integrations, telemetry and workers in the test environment.

Report security concerns privately to the repository owner using GitHub private vulnerability reporting when available. If unavailable, request a private contact method without describing the vulnerability in public. Provide affected versions, expected and actual behavior, and a minimal synthetic reproduction. Never send real identifiers, credentials, logs, database files or private site configuration.
