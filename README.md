# Harmony Sweets

Digital menu + cart + branded PDF quote + owner dashboard. React, TypeScript, Vite, FastAPI, PostgreSQL (Neon), SQLite for local development and ReportLab.

## Development
Requires Python 3.11+ and Node.js 22+.

1. Extract the supplied HarmonySweets-assets.zip at the repository root (it contains assets/). The images are not in Git; see the import script if you have the original PDFs.
2. From the root, create a virtual environment and install dependencies:
   - python -m venv .venv
   - Linux/macOS: source .venv/bin/activate
   - Windows PowerShell: .venv/Scripts/Activate.ps1
   - pip install -r backend/requirements.txt
3. Configure environment variables ADMIN_PASSWORD (at least 12 characters), COOKIE_SECURE=0 for local HTTP only, optionally WHATSAPP_NUMBER (default 14374192018) and CURRENCY (default CAD).
4. Run: uvicorn backend.main:app --reload --port 8000
5. In another terminal: cd frontend && npm install && npm run dev
6. Menu: http://localhost:5173 ; admin: http://localhost:5173/#admin

## Production
Build with cd frontend && npm install && npm run build. Start FastAPI from the root with uvicorn backend.main:app --host 127.0.0.1 --port 8000, behind an HTTPS reverse proxy. Use one worker (sessions and login throttling are process-local). Set COOKIE_SECURE=1 and a strong ADMIN_PASSWORD. Preserve backend/data/ and assets/ across deploys and back them up. Set a reverse-proxy request body limit (10 MB) and rate limits on login and PDF creation. Do not expose development servers.

PDFs expire after 24 hours. The WhatsApp button opens the owner chat with a link to the PDF, not a direct file attachment. A separate Share PDF option uses native file sharing on supported browsers. A customer must press Send in WhatsApp. No payment or tax calculation is implemented; requests are not confirmed sales.

Seeded from the two provided menus (48 items). Medium/Large mappings and CAD are inferred; confirm with owner. Fatayer M/R labels kept as printed. Descriptions absent from source are empty. Initial product photographs can be restored with the import script. New images are stored in Cloudinary; PDF files remain in the configured database.

## Render deployment (Neon)
Connect the repository with a Render Blueprint, using render.yaml at the root, or create a Docker web service manually. Choose the desired plan (free is the default in the blueprint). Enter DATABASE_URL privately using your Neon connection string, and ADMIN_PASSWORD (12+ characters). No secrets belong in Git. The Dockerfile builds the frontend and serves it with FastAPI; no second service is required. The initial start creates the isolated harmony_sweets schema and seeds 48 products and two categories once. No other schemas are modified. Existing product edits are not overwritten on restart.

Open /#admin, sign in, and upload HarmonySweets-assets.zip using Import original menu photos (ZIP). The 49 images (including logo) are uploaded to Cloudinary. Existing Neon images remain readable until migrated; a small logo copy is retained for PDF generation. New uploads and 24-hour PDF files persist across redeploys. The free instance can sleep and cold starts are expected. Check /api/health and /api/menu after deploy. Back up the database and review rate limits and storage before high-volume use.

## Cloudinary
Set CLOUDINARY_URL in the Render service's Environment tab (from Cloudinary Console > API Keys). It has the form cloudinary://API_KEY:API_SECRET@CLOUD_NAME. Do not commit credentials. New product photos and ZIP imports require Cloudinary; existing images remain readable before configuration. From the owner dashboard choose Migrate existing images to Cloudinary to copy legacy Neon images in batches without deleting them. ZIP import runs in four-image batches; retrying the import is safe because Cloudinary public IDs incorporate the image digest. Image aliases redirect to the Cloudinary HTTPS delivery URL. Original Neon media is retained for rollback, including a logo copy for PDF generation. No automatic cloud resource deletion is performed.

The Cloudinary connection value may be pasted with a surrounding quote or the `CLOUDINARY_URL=` prefix; these are normalized. Invalid values do not crash the website; uploads return HTTP 503 until configured correctly. Never paste the secret into GitHub.

## Production proxy and security checks
Admin sessions (hashed with the admin password) and failed-login/PDF limits persist in the database; new tables are created additively on startup. Password rotation invalidates old sessions. Local per-IP and concurrency guards also apply. Before deploying behind Render, verify the actual trusted ingress proxy addresses and set FORWARDED_ALLOW_IPS to those addresses/CIDRs. Do not set it to * unless direct ingress is prevented and forwarding headers are verified. The conservative default trusts only localhost, which may cause clients behind an unconfigured proxy to share a rate-limit bucket. Test IP isolation, upload limits, PDF generation and secure cookies in a staging environment before merging.

## Connection and cache limits
PostgreSQL uses a bounded client pool (1–4 connections, 5-second checkout timeout) and transaction-local schema/statement timeout. Public menu cache is in-process for 30 seconds; admin writes and media imports invalidate it immediately. Prices in quotes always come from the database, not the cache. Expired PDFs and authentication records are cleaned at startup and every 10 minutes while the service is running. SQLite remains the local fallback. LOG_REQUEST_TIMINGS=1 enables structured per-request timing without paths, IPs, cookies or payloads. Hosted database and Cloudinary credentials are explicitly rejected/removed in unit tests.

The dashboard now sends the original ZIP once, then requests four-image batches by a session-bound temporary token. At most two archives are staged in memory for 20 minutes. If a worker restarts, select the ZIP again. The legacy offset endpoint is retained. Public Cloudinary images request responsive widths and fall back to their original URL if transformations fail.

See [production readiness checklist](docs/production-readiness.md) for staging verification, backup/restore, proxy settings, role review and monitoring.
