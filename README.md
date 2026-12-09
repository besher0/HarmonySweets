# Harmony Sweets

Digital menu + cart + branded PDF quote + owner dashboard. React, TypeScript, Vite, FastAPI, SQLite and ReportLab.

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

Seeded from the two provided menus (48 items). Medium/Large mappings and CAD are inferred; confirm with owner. Fatayer M/R labels kept as printed. Descriptions absent from source are empty. Initial product photographs can be restored with the import script. Admin uploads use local storage.
