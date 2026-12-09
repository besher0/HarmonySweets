import type { Product } from "./types";
import { fmt } from "./api";
import { Photo } from "./Photo";

export function AdminProductCard({
  product: p,
  category,
  currency,
  busy,
  onEdit,
  onDelete,
}: {
  product: Product;
  category: string;
  currency: string;
  busy: boolean;
  onEdit: () => void;
  onDelete: () => void;
}) {
  return (
    <article className="admin-product-card">
      <div className="admin-card-photo">
        <Photo src={p.image} alt={p.name} />
        <span
          className={
            "admin-card-status " + (p.active ? "is-visible" : "is-hidden")
          }
        >
          <i aria-hidden="true" />
          {p.active ? "Visible" : "Hidden"}
        </span>
      </div>
      <div className="admin-card-content">
        <span className="admin-card-category">{category}</span>
        <h3>{p.name}</h3>
        {p.description && (
          <p className="admin-card-description">{p.description}</p>
        )}
        <div className="admin-card-variants">
          {p.variants.map((v) => (
            <div key={v.name}>
              <span>{v.name}</span>
              <strong>{fmt(v.price_cents, currency)}</strong>
            </div>
          ))}
        </div>
        <div className="admin-card-actions">
          <button
            className="primary"
            disabled={busy}
            onClick={onEdit}
            aria-label={"Edit " + p.name}
          >
            Edit product
          </button>
          <button
            className="danger"
            disabled={busy}
            onClick={onDelete}
            aria-label={"Delete " + p.name}
          >
            Delete
          </button>
        </div>
      </div>
    </article>
  );
}
