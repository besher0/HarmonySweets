import { useEffect, useState } from "react";
import type { Menu, Product, Category } from "./types";
import { api, errorText, ApiError } from "./api";
import { Logo } from "./Photo";
import { AdminProductCard } from "./AdminProductCard";
import { ProductEditor } from "./ProductEditor";
import { CategoryEditor } from "./CategoryEditor";
import { MediaPanel } from "./MediaPanel";
const blankProduct = (category_id: number): Product => ({
  id: 0,
  category_id,
  name: "",
  description: "",
  image: "",
  position: 0,
  active: true,
  variants: [{ name: "Standard", price_cents: 0 }],
});
export function Admin() {
  const [menu, setMenu] = useState<Menu | null>(null),
    [password, setPassword] = useState(""),
    [err, setErr] = useState(""),
    [tab, setTab] = useState<"products" | "categories">("products"),
    [product, setProduct] = useState<Product | null>(null),
    [cat, setCat] = useState<Category | null>(null),
    [filter, setFilter] = useState(""),
    [busy, setBusy] = useState(false),
    [categoryFilter, setCategoryFilter] = useState(0),
    [visibility, setVisibility] = useState("all"),
    [page, setPage] = useState(1),
    [checking, setChecking] = useState(true);
  const refresh = () => api<Menu>("/api/admin/menu").then(setMenu);
  useEffect(() => {
    refresh()
      .catch((e) => {
        if (!(e instanceof ApiError && e.status === 401)) setErr(errorText(e));
      })
      .finally(() => setChecking(false));
  }, []);
  async function run(task: () => Promise<unknown>) {
    setErr("");
    setBusy(true);
    try {
      await task();
    } catch (e) {
      if (e instanceof ApiError && e.status === 401 && menu) {
        setMenu(null);
        setProduct(null);
        setCat(null);
        setErr("Your session expired. Please sign in again.");
      } else setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  const mutate = (path: string, method: string, body?: unknown) =>
    api(path, {
      method,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  async function saveProduct() {
    if (!product) return;
    await mutate(
      "/api/admin/products" + (product.id ? "/" + product.id : ""),
      product.id ? "PUT" : "POST",
      product,
    );
    setProduct(null);
    await refresh();
  }
  async function saveCat() {
    if (!cat) return;
    await mutate(
      "/api/admin/categories" + (cat.id ? "/" + cat.id : ""),
      cat.id ? "PUT" : "POST",
      cat,
    );
    setCat(null);
    await refresh();
  }
  const filtered =
    menu?.products.filter(
      (p) =>
        p.name.toLowerCase().includes(filter.trim().toLowerCase()) &&
        (!categoryFilter || p.category_id === categoryFilter) &&
        (visibility === "all" || p.active === (visibility === "visible")),
    ) || [];
  const pageSize = 12;
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, pages);
  const pageProducts = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize,
  );
  useEffect(() => {
    setPage(1);
  }, [filter, categoryFilter, visibility]);
  if (checking)
    return (
      <main className="login">
        <p role="status">Loading dashboard…</p>
      </main>
    );
  if (!menu)
    return (
      <main className="login">
        <Logo />
        <div className="eyebrow">HARMONY SWEETS · MANAGEMENT</div>
        <h1>Welcome back.</h1>
        <p className="muted">Sign in to manage your menu.</p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void run(async () => {
              await mutate("/api/admin/login", "POST", { password });
              setPassword("");
              await refresh();
            });
          }}
        >
          <label>
            Password
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          {err && (
            <p role="alert" className="error">
              {err}
            </p>
          )}
          <button className="primary wide" disabled={busy}>
            Sign in
          </button>
        </form>
        <a href="#">Back to menu</a>
      </main>
    );
  return (
    <div className="admin-shell">
      <aside className="admin-sidebar">
        <a className="wordmark" href="#">
          <span className="brand-mark">H</span>
          <span>
            HARMONY <em>Sweets</em>
          </span>
        </a>
        <div className="eyebrow">WORKSPACE</div>
        <nav>
          <button
            className={tab === "products" ? "active" : ""}
            onClick={() => setTab("products")}
          >
            ▦ <span>Products</span>
          </button>
          <button
            className={tab === "categories" ? "active" : ""}
            onClick={() => setTab("categories")}
          >
            ▤ <span>Categories</span>
          </button>
          <a href="#">
            ↗ <span>View storefront</span>
          </a>
        </nav>
        <button
          className="sign-out"
          onClick={() =>
            void run(async () => {
              await mutate("/api/admin/logout", "POST");
              setMenu(null);
            })
          }
        >
          Sign out
        </button>
      </aside>
      <main className="admin">
        <div className="admin-heading">
          <div>
            <div className="eyebrow">OWNER DASHBOARD</div>
            <h1>Manage menu</h1>
            <p>Keep your collection fresh and up to date.</p>
          </div>
          <a className="button outline" href="#">
            View storefront ↗
          </a>
        </div>
        <MediaPanel busy={busy} run={run} refresh={refresh} />
        <div className="stats">
          <div>
            <span>Menu products</span>
            <b>{menu.products.length}</b>
            <small>In your collection</small>
          </div>
          <div>
            <span>Categories</span>
            <b>{menu.categories.length}</b>
            <small>Menu sections</small>
          </div>
          <div>
            <span>Active products</span>
            <b>{menu.products.filter((p) => p.active).length}</b>
            <small>Visible to customers</small>
          </div>
        </div>
        <div className="admin-section-heading">
          <h2>{tab === "products" ? "Products" : "Categories"}</h2>
          <span>Manage your {tab}</span>
        </div>
        {err && (
          <p role="alert" className="error">
            {err}
          </p>
        )}
        {tab === "products" ? (
          <>
            <div className="admin-product-toolbar">
              <input
                aria-label="Search products"
                placeholder="Search products…"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
              />
              <select
                aria-label="Filter by category"
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(Number(e.target.value))}
              >
                <option value={0}>All categories</option>
                {menu.categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <select
                aria-label="Filter by visibility"
                value={visibility}
                onChange={(e) => setVisibility(e.target.value)}
              >
                <option value="all">All statuses</option>
                <option value="visible">Visible</option>
                <option value="hidden">Hidden</option>
              </select>
              <button
                className="primary"
                disabled={busy || !menu.categories.length}
                onClick={() => setProduct(blankProduct(menu.categories[0].id))}
              >
                + Add product
              </button>
            </div>
            <div className="admin-results">
              <span>{filtered.length} products</span>
              <span>
                {filtered.length
                  ? (currentPage - 1) * pageSize +
                    1 +
                    "–" +
                    Math.min(currentPage * pageSize, filtered.length) +
                    " of " +
                    filtered.length
                  : "No results"}
              </span>
            </div>
            <div className="admin-product-grid">
              {pageProducts.map((p) => (
                <AdminProductCard
                  key={p.id}
                  product={p}
                  category={
                    menu.categories.find((c) => c.id === p.category_id)?.name ||
                    "Uncategorized"
                  }
                  currency={menu.currency}
                  busy={busy}
                  onEdit={() =>
                    setProduct({
                      ...p,
                      variants: p.variants.map((v) => ({ ...v })),
                    })
                  }
                  onDelete={() => {
                    if (confirm("Delete " + p.name + "?"))
                      void run(async () => {
                        await mutate("/api/admin/products/" + p.id, "DELETE");
                        await refresh();
                      });
                  }}
                />
              ))}
            </div>
            {filtered.length === 0 && (
              <div className="admin-empty">No products match your filters.</div>
            )}
            {pages > 1 && (
              <nav className="admin-pagination" aria-label="Product pages">
                <button
                  disabled={currentPage <= 1}
                  onClick={() => setPage(currentPage - 1)}
                >
                  ← Previous
                </button>
                <span>
                  Page {currentPage} of {pages}
                </span>
                <button
                  disabled={currentPage >= pages}
                  onClick={() => setPage(currentPage + 1)}
                >
                  Next →
                </button>
              </nav>
            )}
          </>
        ) : (
          <>
            <button
              className="primary"
              onClick={() =>
                setCat({ id: 0, name: "", position: 0, active: true })
              }
            >
              + Add category
            </button>
            <div className="admin-list">
              {menu.categories.map((c) => (
                <article className="admin-row" key={c.id}>
                  <div className="grow">
                    <b>{c.name}</b>
                    <small>
                      {c.active ? "Visible" : "Hidden"} · Order {c.position}
                    </small>
                  </div>
                  <button onClick={() => setCat({ ...c })}>Edit</button>
                  <button
                    disabled={busy}
                    className="danger"
                    onClick={() => {
                      if (confirm("Delete category?"))
                        void run(async () => {
                          await mutate(
                            "/api/admin/categories/" + c.id,
                            "DELETE",
                          );
                          await refresh();
                        });
                    }}
                  >
                    Delete
                  </button>
                </article>
              ))}
            </div>
          </>
        )}
      </main>
      {product && (
        <ProductEditor
          product={product}
          setProduct={setProduct}
          menu={menu}
          busy={busy}
          err={err}
          run={run}
          saveProduct={saveProduct}
        />
      )}
      {cat && (
        <CategoryEditor
          cat={cat}
          setCat={setCat}
          busy={busy}
          err={err}
          run={run}
          saveCat={saveCat}
        />
      )}
    </div>
  );
}
