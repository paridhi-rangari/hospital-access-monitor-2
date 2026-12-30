const BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export function getSession() {
  try {
    return JSON.parse(sessionStorage.getItem("session")) || null;
  } catch {
    return null;
  }
}

export function saveSession(session) {
  sessionStorage.setItem("session", JSON.stringify(session));
}

export function clearSession() {
  sessionStorage.removeItem("session");
}

export async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const session = getSession();
  if (session?.token) headers.Authorization = `Bearer ${session.token}`;

  let payload;
  if (form) {
    payload = new URLSearchParams(form);
    headers["Content-Type"] = "application/x-www-form-urlencoded";
  } else if (body) {
    payload = JSON.stringify(body);
    headers["Content-Type"] = "application/json";
  }

  let res;
  try {
    res = await fetch(BASE + path, { method, headers, body: payload });
  } catch {
    throw new Error("Cannot reach the server. Start the API and try again.");
  }

  // An expired or invalid token sends the person back to the sign-in page
  if (res.status === 401 && session?.token) {
    clearSession();
    window.location.reload();
  }

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${res.status})`);
  }
  return data;
}
