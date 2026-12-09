import type { Product } from "./types";
import { fmt } from "./api";
import { Photo } from "./Photo";

export function ProductCard({
  p,
  categoryName,
  currency,
  select,
}: {
  p: Product;
  categoryName: string;
  currency?: string;
  select: (p: Product) => void;
}) {
  return (
    <article className="product">
      <button
        className="product-photo"
        aria-label={"View " + p.name}
        onClick={() => select(p)}
      >
        <Photo src={p.image} alt={p.name} />
        <span className="photo-tag">
          {p.variants.length > 1
            ? p.variants.length + " sizes"
            : p.variants[0]?.name || "Standard"}
        </span>
        <span className="photo-view" aria-hidden="true">
          ↗
        </span>
      </button>
      <div className="product-body">
        <div className="product-category">{categoryName}</div>
        <h3>{p.name}</h3>
        {p.description && <p>{p.description}</p>}
        <div className="product-bottom">
          <div className="price">
            {p.variants.length > 1 && <small>Starting from</small>}
            {fmt(Math.min(...p.variants.map((v) => v.price_cents)), currency)}
          </div>
          {p.variants.length > 1 && (
            <span className="variant-hint">Choose your size</span>
          )}
        </div>
        <button className="add-product" onClick={() => select(p)}>
          <span>
            {p.variants.length > 1 ? "Select options" : "Add to order"}
          </span>
          <span aria-hidden="true">+</span>
        </button>
      </div>
    </article>
  );
}
