# Production readiness and release checklist

This branch is not deployed. All automated checks use disposable SQLite/PostgreSQL and a local container. Do not point tests at a hosted production database or real Cloudinary account.

## Staging before merge

1. Provision an isolated staging service, Neon database/branch, and Cloudinary product environment with separate credentials. Do not copy production secrets into a test workflow.
2. Build the branch in Docker, set ADMIN_PASSWORD (12+ characters), COOKIE_SECURE=1, DATABASE_URL and CLOUDINARY_URL through environment settings. Verify the app's public URL and TLS.
3. Confirm the trusted Render ingress proxy IPs/CIDRs with Render. Set FORWARDED_ALLOW_IPS to the verified chain, never wildcard trust. Test forged forwarding headers, two independent clients and 429/Retry-After on staging. Until verified, the default is conservative and clients may share a proxy bucket.
4. Sign in, open Menu photography and run Check Cloudinary connection. Upload one staging-only image, verify its delivery and responsive versions, import the original ZIP and check every product's image. Remove only the staging test product/asset afterwards. The ping is an authenticated connectivity check, not an upload test.
5. Check menu, categories, prices, cart, PDF download and WhatsApp link on desktop and mobile. Compare screenshots with the actual photos. CI screenshots may contain placeholders.
6. Run scripts/inspect_db_permissions.sql using the intended app role on staging. Verify no SUPERUSER/CREATEROLE/CREATEDB/BYPASSRLS privileges unless explicitly justified. The current startup initializer needs CREATE on its application schema, so separate migration/runtime roles require an explicitly planned migration. Do not revoke permissions blindly.
7. Test a backup restore in a different empty staging database. Prefer Neon direct (non-pooled) connection and a secure password mechanism such as a protected pgpass file. Use pg_dump --format=custom --schema=harmony_sweets to a protected file, then pg_restore --no-owner --no-acl into the new database. Compare row counts, actual menu and image mappings. Database backup does not contain Cloudinary assets; retain the originals or separate Cloudinary backups. Never restore over production.
8. Enable LOG_REQUEST_TIMINGS=1 temporarily to inspect structured route-group latency, 429/5xx errors and resource usage in Render. Monitor Cloudinary quotas and Neon connections/storage. No request URLs or bearer tokens are logged by the application; review platform-level logs separately.
9. Review all CI checks, npm and pip audits, then approve merge and deployment separately. Rotate previously exposed production credentials only with explicit approval.

## CI coverage

- Backend and isolated PostgreSQL tests, concurrency and proxy simulation.
- Secret history pattern scan (limited rule coverage), lint, formatting, dependency audits and build.
- PostgreSQL logical backup and restore into a second disposable database.
- Real Docker/Chromium workflow, screenshots and bounded local HTTP timings. These are not measurements of hosted Render/Neon performance.

## Rollback

Keep the previous production commit and verified backup. New auth/rate-limit tables are additive. A previous app version can ignore them. Do not delete production tables or restore a backup over live data without a separate reviewed recovery plan.

The production-profile CI starts the app with Render-mode settings and a disposable non-superuser PostgreSQL role. It verifies proxy IP isolation, secure-cookie attributes, production security headers, disabled documentation, logout and concurrent menu requests. It does not prove the real Render ingress network or validate production credentials. The app role owns its dedicated test database so startup initialization is allowed; this is not a production least-privilege migration.
