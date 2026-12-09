import type { Line, Product, Variant, Quote } from "./types";
import { fmt } from "./api";
import { Photo, Bag } from "./Photo";

type CartLine = { l: Line; p?: Product; v?: Variant };
export function CartDrawer({
  lines,
  count,
  total,
  currency,
  err,
  busy,
  quote,
  hasPdf,
  change,
  makePdf,
  share,
  onClose,
}: {
  lines: CartLine[];
  count: number;
  total: number;
  currency?: string;
  err: string;
  busy: boolean;
  quote: Quote | null;
  hasPdf: boolean;
  change: (id: number, v: string, n: number) => void;
  makePdf: () => Promise<void>;
  share: () => void;
  onClose: () => void;
}) {
  return (
    <div className="overlay" onClick={onClose}>
      <section
        role="dialog"
        aria-modal="true"
        aria-label="Your cart"
        className="drawer"
        onClick={(e) => e.stopPropagation()}
      >
        <button className="close" onClick={onClose} aria-label="Close">
          ×
        </button>
        <div className="eyebrow">YOUR ORDER</div>
        <h2>
          Shopping bag <span className="bag-count">{count}</span>
        </h2>
        {lines.length === 0 && (
          <div className="empty-cart">
            <Bag />
            <h3>Your bag is empty</h3>
            <p>Find something delicious in our menu.</p>
            <button onClick={onClose}>Explore menu</button>
          </div>
        )}
        {lines.map(({ l, p, v }) => (
          <div className="cart-row" key={l.product_id + "-" + l.variant}>
            <div className="cart-thumb">
              <Photo
                src={p?.image || ""}
                alt={p?.name || "Item"}
                sizes="65px"
              />
            </div>
            <div className="cart-info">
              <b>{p?.name || "Unavailable item"}</b>
              <p>
                {l.variant} · {v ? fmt(v.price_cents, currency) : "Unavailable"}
              </p>
              <div className="quantity small">
                <button onClick={() => change(l.product_id, l.variant, -1)}>
                  −
                </button>
                <span>{l.quantity}</span>
                <button onClick={() => change(l.product_id, l.variant, 1)}>
                  +
                </button>
                <button
                  className="text-button"
                  onClick={() => change(l.product_id, l.variant, -l.quantity)}
                >
                  Remove
                </button>
              </div>
            </div>
            <b>{v ? fmt(v.price_cents * l.quantity, currency) : "—"}</b>
          </div>
        ))}
        <div className="total">
          <span>Estimated total</span>
          <b>{fmt(total, currency)}</b>
        </div>
        <p className="muted">
          Tax, delivery and availability confirmed by owner.
        </p>
        {err && (
          <p className="error" role="alert">
            {err}
          </p>
        )}
        <button
          className="primary wide"
          disabled={busy || !lines.length || lines.some((l) => !l.v)}
          onClick={makePdf}
        >
          {busy
            ? "Preparing PDF…"
            : quote
              ? "Regenerate PDF"
              : "Prepare order PDF"}
        </button>
        {quote && hasPdf && (
          <div className="export">
            <p>
              Confirmed menu prices:{" "}
              <b>{fmt(quote.total_cents, quote.currency)}</b>
            </p>
            <a className="button outline wide" href={quote.pdf_path} download>
              Download PDF
            </a>
            <a
              className="button primary wide"
              target="_blank"
              rel="noopener noreferrer"
              href={
                "https://wa.me/" +
                quote.phone +
                "?text=" +
                encodeURIComponent(
                  "Hello Harmony Sweets! I would like to order. Estimated total: " +
                    fmt(quote.total_cents, quote.currency) +
                    "\nMy order PDF (valid for 24 hours): " +
                    new URL(quote.pdf_path, location.origin).href,
                )
              }
            >
              Send PDF link to WhatsApp
            </a>
            <button className="outline wide" onClick={share}>
              Share actual PDF file
            </button>
            <small>
              Choose the owner in WhatsApp when sharing a file. For a direct
              chat, use the PDF link.
            </small>
          </div>
        )}
      </section>
    </div>
  );
}
