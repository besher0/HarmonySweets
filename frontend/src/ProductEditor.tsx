import type { Dispatch, SetStateAction } from "react";
import type { Menu, Product } from "./types";
import { api } from "./api";
import { Photo } from "./Photo";

export function ProductEditor({
  product,
  setProduct,
  menu,
  busy,
  err,
  run,
  saveProduct,
}: {
  product: Product;
  setProduct: Dispatch<SetStateAction<Product | null>>;
  menu: Menu;
  busy: boolean;
  err: string;
  run: (task: () => Promise<unknown>) => Promise<void>;
  saveProduct: () => Promise<void>;
}) {
  return (
    <div className="overlay">
      <form
        className="modal edit"
        onSubmit={(e) => {
          e.preventDefault();
          void run(saveProduct);
        }}
      >
        <button
          type="button"
          className="close"
          aria-label="Close product editor"
          disabled={busy}
          onClick={() => setProduct(null)}
        >
          ×
        </button>
        <h2>{product.id ? "Edit product" : "New product"}</h2>
        <label>
          Name
          <input
            required
            value={product.name}
            onChange={(e) => setProduct({ ...product, name: e.target.value })}
          />
        </label>
        <label>
          Category
          <select
            value={product.category_id}
            onChange={(e) =>
              setProduct({ ...product, category_id: Number(e.target.value) })
            }
          >
            {menu.categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Description
          <textarea
            value={product.description}
            onChange={(e) =>
              setProduct({ ...product, description: e.target.value })
            }
          />
        </label>
        <div className="admin-editor-photo">
          <Photo src={product.image} alt={product.name} />
        </div>
        <label>
          Upload photo
          <input
            type="file"
            accept="image/*"
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f)
                void run(async () => {
                  const form = new FormData();
                  form.append("file", f);
                  const r = await api<{ image: string }>("/api/admin/upload", {
                    method: "POST",
                    body: form,
                  });
                  setProduct((p) => (p ? { ...p, image: r.image } : p));
                });
            }}
          />
        </label>
        <label>
          Display order
          <input
            type="number"
            min="0"
            value={product.position}
            onChange={(e) =>
              setProduct({ ...product, position: Number(e.target.value) })
            }
          />
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={product.active}
            onChange={(e) =>
              setProduct({ ...product, active: e.target.checked })
            }
          />{" "}
          Visible in menu
        </label>
        <h3>Sizes & prices</h3>
        {product.variants.map((v, i) => (
          <div className="variant" key={i}>
            <label>
              Size
              <input
                required
                value={v.name}
                onChange={(e) =>
                  setProduct({
                    ...product,
                    variants: product.variants.map((x, j) =>
                      j === i ? { ...x, name: e.target.value } : x,
                    ),
                  })
                }
              />
            </label>
            <label>
              Price ({menu?.currency})
              <input
                required
                type="number"
                min="0"
                step="0.01"
                value={v.price_cents / 100}
                onChange={(e) =>
                  setProduct({
                    ...product,
                    variants: product.variants.map((x, j) =>
                      j === i
                        ? {
                            ...x,
                            price_cents: Math.round(
                              Number(e.target.value) * 100,
                            ),
                          }
                        : x,
                    ),
                  })
                }
              />
            </label>
            <button
              type="button"
              disabled={product.variants.length === 1}
              onClick={() =>
                setProduct({
                  ...product,
                  variants: product.variants.filter((_, j) => j !== i),
                })
              }
            >
              ×
            </button>
          </div>
        ))}
        <button
          type="button"
          onClick={() =>
            setProduct({
              ...product,
              variants: [...product.variants, { name: "", price_cents: 0 }],
            })
          }
        >
          + Add size
        </button>
        {err && <p className="error">{err}</p>}
        <button className="primary wide" disabled={busy}>
          Save product
        </button>
      </form>
    </div>
  );
}
