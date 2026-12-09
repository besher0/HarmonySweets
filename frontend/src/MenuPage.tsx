import { useEffect, useState, useRef } from "react";
import type { Menu, Product, Line, Quote } from "./types";
import { api, fmt, errorText } from "./api";
import { Photo, Bag, Logo } from "./Photo";
import { ProductCard } from "./ProductCard";
import { ProductDetails } from "./ProductDetails";
import { CartDrawer } from "./CartDrawer";
function readCart(): Line[] {
  try {
    const x = JSON.parse(localStorage.getItem("harmony-cart") || "[]");
    return Array.isArray(x)
      ? x
          .filter(
            (l) =>
              Number.isInteger(l.product_id) &&
              typeof l.variant === "string" &&
              Number.isInteger(l.quantity) &&
              l.quantity > 0 &&
              l.quantity <= 999,
          )
          .slice(0, 100)
      : [];
  } catch {
    return [];
  }
}
export function MenuPage() {
  const [menu, setMenu] = useState<Menu | null>(null),
    [err, setErr] = useState(""),
    [category, setCategory] = useState(0),
    [search, setSearch] = useState(""),
    [cart, setCart] = useState<Line[]>(readCart),
    [open, setOpen] = useState(false),
    [selected, setSelected] = useState<Product | null>(null),
    [variant, setVariant] = useState(""),
    [qty, setQty] = useState(1),
    [quote, setQuote] = useState<Quote | null>(null),
    [pdf, setPdf] = useState<File | null>(null),
    [busy, setBusy] = useState(false);
  const cartVersion = useRef(0);
  const load = () =>
    api<Menu>("/api/menu")
      .then(setMenu)
      .catch((e) => setErr(errorText(e)));
  useEffect(() => {
    void load();
  }, []);
  useEffect(() => {
    try {
      localStorage.setItem("harmony-cart", JSON.stringify(cart));
    } catch {}
    setQuote(null);
    setPdf(null);
  }, [cart]);
  const lines = cart.map((l) => {
    const p = menu?.products.find((p) => p.id === l.product_id);
    const v = p?.variants.find((v) => v.name === l.variant);
    return { l, p, v };
  });
  const count = cart.reduce((a, l) => a + l.quantity, 0),
    total = lines.reduce(
      (a, { l, v }) => a + (v?.price_cents || 0) * l.quantity,
      0,
    );
  function change(id: number, v: string, n: number) {
    cartVersion.current++;
    setCart((prev) => {
      const old = prev.find((l) => l.product_id === id && l.variant === v);
      const q = Math.min(999, (old?.quantity || 0) + n);
      const rest = prev.filter((l) => l.product_id !== id || l.variant !== v);
      return q > 0
        ? [...rest, { product_id: id, variant: v, quantity: q }]
        : rest;
    });
  }
  function select(p: Product) {
    setSelected(p);
    setVariant(p.variants[0].name);
    setQty(1);
  }
  async function makePdf() {
    const version = cartVersion.current;
    setBusy(true);
    setErr("");
    setQuote(null);
    setPdf(null);
    try {
      const q = await api<Quote>("/api/orders/pdf", {
        method: "POST",
        body: JSON.stringify({ items: cart }),
      });
      const r = await fetch(q.pdf_path);
      if (!r.ok) throw new Error("Could not load PDF");
      const file = new File([await r.blob()], "HarmonySweets-order.pdf", {
        type: "application/pdf",
      });
      if (cartVersion.current === version) {
        setPdf(file);
        setQuote(q);
      }
    } catch (e) {
      if (cartVersion.current === version) setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  function share() {
    if (!pdf) return;
    if (navigator.canShare?.({ files: [pdf] })) {
      navigator
        .share({ files: [pdf], title: "Harmony Sweets order" })
        .catch((e) => {
          if (e.name !== "AbortError") setErr(errorText(e));
        });
    } else
      setErr(
        "File sharing is unavailable here. Download the PDF or send its link in WhatsApp.",
      );
  }
  const visible =
    menu?.products.filter(
      (p) =>
        (!category || p.category_id === category) &&
        (p.name + " " + p.description)
          .toLowerCase()
          .includes(search.toLowerCase()),
    ) || [];
  const featured =
    menu?.products
      .filter((p) => p.image)
      .filter(
        (p, i, a) => a.findIndex((x) => x.category_id === p.category_id) === i,
      )
      .slice(0, 2) || [];
  return (
    <>
      <header className="top">
        <a className="wordmark" href="#">
          <span className="brand-mark">H</span>
          <span>
            HARMONY <em>Sweets</em>
          </span>
        </a>
        <nav className="header-links">
          <a href="#collection">Our menu</a>
          <a
            href={"https://wa.me/" + (menu?.phone || "14374192018")}
            target="_blank"
            rel="noopener noreferrer"
          >
            Contact
          </a>
        </nav>
        <button
          className="cart-button"
          onClick={() => {
            setOpen(true);
            setErr("");
          }}
        >
          <Bag /> <span>My cart</span>
          <b>{count}</b>
        </button>
      </header>
      <main className="menu">
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow">
              <span className="tiny-rule" /> HANDCRAFTED DESSERTS & CATERING
            </div>
            <h1>
              Made with care.
              <br />
              <i>Shared with love.</i>
            </h1>
            <p>
              Discover our collection of delicate sweets and savoury dishes,
              made for the moments that matter.
            </p>
            <a
              className="button primary hero-cta"
              href="#collection"
              onClick={(e) => {
                e.preventDefault();
                document
                  .getElementById("collection")
                  ?.scrollIntoView({ behavior: "smooth" });
              }}
            >
              Explore our menu <span aria-hidden="true">↓</span>
            </a>
          </div>
          <div className="hero-art">
            {featured.length > 0 ? (
              <div className="hero-photo-pair">
                {featured.map((p, i) => (
                  <button
                    key={p.id}
                    className={"hero-feature feature-" + i}
                    onClick={() => select(p)}
                    aria-label={"Explore " + p.name}
                  >
                    <Photo src={p.image} alt={p.name} hero />
                    <span>
                      {
                        menu?.categories.find((c) => c.id === p.category_id)
                          ?.name
                      }
                    </span>
                  </button>
                ))}
              </div>
            ) : (
              <div className="hero-arch">
                <Logo />
                <span className="hero-monogram">HARMONY SWEETS</span>
              </div>
            )}
            <span className="hero-star star-one">✧</span>
            <span className="hero-star star-two">✧</span>
          </div>
        </section>
        <div className="collection-intro" id="collection">
          <div>
            <div className="eyebrow">THE COLLECTION</div>
            <h2>Find your favourite.</h2>
          </div>
          <p>
            Choose your favourites, select your sizes and send us your order.
          </p>
        </div>
        {err && !open && (
          <div className="error" role="alert">
            {err}{" "}
            <button
              onClick={() => {
                setErr("");
                void load();
              }}
            >
              Retry
            </button>
          </div>
        )}
        <div className="menu-tools">
          <nav className="filters" aria-label="Menu categories">
            <button
              className={!category ? "active" : ""}
              aria-pressed={!category}
              onClick={() => setCategory(0)}
            >
              All items
            </button>
            {menu?.categories.map((c) => (
              <button
                key={c.id}
                className={category === c.id ? "active" : ""}
                aria-pressed={category === c.id}
                onClick={() => setCategory(c.id)}
              >
                {c.name}
              </button>
            ))}
          </nav>
          <label className="search">
            <span>Search menu</span>
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Find your favourite…"
            />
          </label>
        </div>
        {!menu && !err && (
          <div className="loading-grid" aria-label="Loading menu">
            {Array.from({ length: 8 }, (_, i) => (
              <div className="skeleton" key={i} />
            ))}
          </div>
        )}
        {menu && visible.length === 0 && (
          <p className="empty">No products found.</p>
        )}
        {menu?.categories
          .filter((c) => visible.some((p) => p.category_id === c.id))
          .map((c) => (
            <section key={c.id}>
              <div className="section-heading">
                <h2 className="section-title">{c.name}</h2>
                <span>
                  {visible.filter((p) => p.category_id === c.id).length} items
                </span>
              </div>
              <div className="products">
                {visible
                  .filter((p) => p.category_id === c.id)
                  .map((p) => (
                    <ProductCard
                      key={p.id}
                      p={p}
                      categoryName={c.name}
                      currency={menu?.currency}
                      select={select}
                    />
                  ))}
              </div>
            </section>
          ))}
      </main>
      <footer>
        <div className="footer-brand">
          Harmony <i>Sweets</i>
        </div>
        <p>Something sweet for every occasion.</p>
        <a href={"https://wa.me/" + (menu?.phone || "14374192018")}>
          WhatsApp
        </a>{" "}
        · <a href="https://www.instagram.com/Harmony_Sweet.ca/">Instagram</a>
        <br />
        <a className="admin-link" href="#admin">
          Owner access
        </a>
      </footer>
      {count > 0 && (
        <button
          className="floating"
          onClick={() => {
            setErr("");
            setOpen(true);
          }}
        >
          <span className="floating-label">
            <Bag /> View cart <span className="floating-count">{count}</span>
          </span>
          <b>
            {fmt(total, menu?.currency)} <span aria-hidden="true">→</span>
          </b>
        </button>
      )}
      {selected && (
        <ProductDetails
          selected={selected}
          variant={variant}
          qty={qty}
          setVariant={setVariant}
          setQty={setQty}
          onClose={() => setSelected(null)}
          onAdd={() => {
            change(selected.id, variant, qty);
            setSelected(null);
          }}
          currency={menu?.currency}
        />
      )}
      {open && (
        <CartDrawer
          lines={lines}
          count={count}
          total={total}
          currency={menu?.currency}
          err={err}
          busy={busy}
          quote={quote}
          hasPdf={!!pdf}
          change={change}
          makePdf={makePdf}
          share={share}
          onClose={() => setOpen(false)}
        />
      )}
    </>
  );
}
