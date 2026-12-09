import type { Dispatch, SetStateAction } from "react";
import type { Product } from "./types";
import { fmt } from "./api";
import { Photo } from "./Photo";

export function ProductDetails({
  selected,
  variant,
  qty,
  setVariant,
  setQty,
  onClose,
  onAdd,
  currency,
}: {
  selected: Product;
  variant: string;
  qty: number;
  setVariant: (v: string) => void;
  setQty: Dispatch<SetStateAction<number>>;
  onClose: () => void;
  onAdd: () => void;
  currency?: string;
}) {
  return (
    <div className="overlay" onClick={onClose}>
      <section
        role="dialog"
        aria-modal="true"
        aria-label="Choose product"
        className="modal"
        onClick={(e) => e.stopPropagation()}
      >
        <button className="close" onClick={onClose} aria-label="Close">
          ×
        </button>
        <div className="detail-photo">
          <Photo
            src={selected.image}
            alt={selected.name}
            sizes="(max-width: 720px) 90vw, 600px"
          />
        </div>
        <h2>{selected.name}</h2>
        {selected.description && <p>{selected.description}</p>}
        <fieldset className="size-options">
          <legend>Choose your option</legend>
          {selected.variants.map((v) => (
            <label key={v.name} className={variant === v.name ? "chosen" : ""}>
              <input
                type="radio"
                name="product-size"
                value={v.name}
                checked={variant === v.name}
                onChange={() => setVariant(v.name)}
              />
              <span>{v.name}</span>
              <b>{fmt(v.price_cents, currency)}</b>
            </label>
          ))}
        </fieldset>
        <div className="quantity">
          <button onClick={() => setQty((n) => Math.max(1, n - 1))}>−</button>
          <b>{qty}</b>
          <button onClick={() => setQty((n) => Math.min(999, n + 1))}>+</button>
        </div>
        <button className="primary wide" onClick={onAdd}>
          Add to cart ·{" "}
          {fmt(
            qty *
              (selected.variants.find((v) => v.name === variant)?.price_cents ||
                0),
            currency,
          )}
        </button>
      </section>
    </div>
  );
}
