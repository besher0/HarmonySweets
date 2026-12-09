import { useState } from "react";
import { api } from "./api";

export function MediaPanel({
  busy,
  run,
  refresh,
}: {
  busy: boolean;
  run: (task: () => Promise<unknown>) => Promise<void>;
  refresh: () => Promise<unknown>;
}) {
  const [connected, setConnected] = useState(false);
  return (
    <details className="media-panel">
      <summary>
        Menu photography <span>Cloudinary · Import & migrate</span>
      </summary>
      <div className="toolbar">
        <button
          disabled={busy}
          onClick={() =>
            void run(async () => {
              setConnected(false);
              const result = await api<{ connected: boolean }>(
                "/api/admin/cloudinary/check",
                { method: "POST" },
              );
              setConnected(result.connected);
            })
          }
        >
          Check Cloudinary connection
        </button>
        {connected && <span role="status">Cloudinary connected</span>}
      </div>
      <div className="toolbar">
        <label>
          Import original menu photos (ZIP)
          <input
            type="file"
            accept=".zip,application/zip"
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f)
                void run(async () => {
                  const body = new FormData();
                  body.append("file", f);
                  const stage = await api<{ token: string }>(
                    "/api/admin/import-assets/stage",
                    { method: "POST", body },
                  );
                  let offset: number | null = 0,
                    total = 0;
                  while (offset !== null) {
                    const result: {
                      imported: number;
                      next_offset: number | null;
                    } = await api("/api/admin/import-assets/batch", {
                      method: "POST",
                      body: JSON.stringify({ token: stage.token, offset }),
                    });
                    total += result.imported;
                    offset = result.next_offset;
                  }
                  alert(
                    "Imported " +
                      total +
                      " images to Cloudinary. Reload the menu to see them.",
                  );
                  await refresh();
                });
              e.target.value = "";
            }}
          />
        </label>
        <button
          disabled={busy}
          onClick={() =>
            void run(async () => {
              let remaining = 1,
                migrated = 0;
              while (remaining > 0) {
                const result = await api<{
                  migrated: number;
                  remaining: number;
                }>("/api/admin/migrate-images", { method: "POST" });
                migrated += result.migrated;
                remaining = result.remaining;
                if (result.migrated === 0 && remaining > 0)
                  throw new Error("Migration did not progress");
              }
              alert("Migrated " + migrated + " existing images to Cloudinary.");
              await refresh();
            })
          }
        >
          Migrate existing images to Cloudinary
        </button>
      </div>
    </details>
  );
}
