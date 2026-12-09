import type { Dispatch, SetStateAction } from "react";
import type { Category } from "./types";

export function CategoryEditor({
  cat,
  setCat,
  busy,
  err,
  run,
  saveCat,
}: {
  cat: Category;
  setCat: Dispatch<SetStateAction<Category | null>>;
  busy: boolean;
  err: string;
  run: (task: () => Promise<unknown>) => Promise<void>;
  saveCat: () => Promise<void>;
}) {
  return (
    <div className="overlay">
      <form
        className="modal edit"
        onSubmit={(e) => {
          e.preventDefault();
          void run(saveCat);
        }}
      >
        <button
          type="button"
          className="close"
          aria-label="Close category editor"
          disabled={busy}
          onClick={() => setCat(null)}
        >
          ×
        </button>
        <h2>{cat.id ? "Edit category" : "New category"}</h2>
        <label>
          Name
          <input
            required
            value={cat.name}
            onChange={(e) => setCat({ ...cat, name: e.target.value })}
          />
        </label>
        <label>
          Display order
          <input
            type="number"
            min="0"
            value={cat.position}
            onChange={(e) =>
              setCat({ ...cat, position: Number(e.target.value) })
            }
          />
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={cat.active}
            onChange={(e) => setCat({ ...cat, active: e.target.checked })}
          />
          Visible
        </label>
        {err && <p className="error">{err}</p>}
        <button className="primary wide" disabled={busy}>
          Save category
        </button>
      </form>
    </div>
  );
}
