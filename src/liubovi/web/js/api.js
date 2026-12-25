import { t } from "./i18n.js";

async function call(method, path, body) {
  const form = body instanceof FormData;
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      body: form ? body : body && JSON.stringify(body),
      headers: body && !form ? { "Content-Type": "application/json" } : {},
    });
  } catch {
    throw new Error(t("offline"));
  }
  const data = await response.json().catch(() => null);
  if (response.ok) return data;
  if (data?.code === "not_signed_in") location.reload();
  if (data?.code === "wrong_password") throw new Error(t("wrongPassword"));
  if (data?.code === "provider_unavailable") throw new Error(`${t("notConfigured")} ${data.detail}`);
  throw Object.assign(new Error(typeof data?.detail === "string" ? data.detail : t("invalid")), { status: response.status });
}

export const get = (path) => call("GET", path);
export const post = (path, body) => call("POST", path, body);
export const put = (path, body) => call("PUT", path, body);
export const del = (path) => call("DELETE", path);
