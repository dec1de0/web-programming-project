const KEY = "bitrate.session";
export function session() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY));
    return saved?.token && saved.expires > Date.now() ? saved : null;
  } catch {
    return null;
  }
}
export function setSession(token, user) {
  sessionStorage.setItem(
    KEY,
    JSON.stringify({
      token: token.access_token,
      expires: Date.now() + token.expires_in * 1000,
      user,
    }),
  );
}
export function clearSession() {
  sessionStorage.removeItem(KEY);
}
export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}
export async function api(path, { method = "GET", body, auth = true } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const current = session();
  if (auth && current) headers.Authorization = `Bearer ${current.token}`;
  if (auth && !current) {
    clearSession();
    window.dispatchEvent(new Event("session-expired"));
    throw new ApiError("Please sign in to continue.", 401);
  }
  let response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(path.endsWith("/website-review") ? 117000 : 105000),
    });
  } catch (error) {
    throw new ApiError(
      error.name === "TimeoutError"
        ? "The request timed out. Check project history before retrying."
        : "Cannot reach BitRate. Check your connection and try again.",
      0,
    );
  }
  const data =
    response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && auth) {
      clearSession();
      window.dispatchEvent(new Event("session-expired"));
    }
    const message =
      data?.error?.message ||
      (Array.isArray(data?.detail)
        ? data.detail
            .map(
              (e) =>
                `${e.loc?.filter((v) => v !== "body").join(".") || "Request"}: ${e.msg}`,
            )
            .join(" · ")
        : data?.detail) ||
      `Request failed (${response.status}). Please try again.`;
    throw new ApiError(message, response.status);
  }
  return data;
}
export async function allItems(path) {
  let items = [],
    offset = 0;
  while (true) {
    const page = await api(
      `${path}${path.includes("?") ? "&" : "?"}limit=100&offset=${offset}`,
    );
    items.push(...page.items);
    offset += page.items.length;
    if (offset >= page.total || !page.items.length) return items;
  }
}
