export const fmt = (n: number, c = "CAD") =>
  new Intl.NumberFormat("en-CA", { style: "currency", currency: c }).format(
    n / 100,
  );
export const errorText = (e: unknown) =>
  e instanceof Error ? e.message : String(e);
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!(init.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  if (path.startsWith("/api/admin")) headers.set("X-Harmony-Admin", "1");
  const r = await fetch(path, { ...init, headers, credentials: "same-origin" });
  if (!r.ok) {
    const b = await r.json().catch(() => ({}));
    throw new ApiError(
      r.status,
      typeof b.detail === "string"
        ? b.detail
        : "Request failed (" + r.status + ")",
    );
  }
  return r.json();
}
