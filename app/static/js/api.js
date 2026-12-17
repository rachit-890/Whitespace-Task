// Calls to the JSON API. Role and subject travel as headers on every request;
// the server checks them every time (the role switch is a demo device, not a login).

const identity = { role: null, subject: null };

export function setIdentity(role, subject) {
  identity.role = role;
  identity.subject = subject;
}

export async function api(path) {
  const headers = {};
  if (identity.role) headers["X-Role"] = identity.role;
  if (identity.subject) headers["X-Subject"] = identity.subject;
  try {
    const response = await fetch(path, { headers, cache: "no-store" });
    let body = null;
    try {
      body = await response.json();
    } catch (_) {
      body = null;
    }
    return { status: response.status, ok: response.ok, body };
  } catch (_) {
    return { status: 0, ok: false, body: null }; // network failure
  }
}

export const enc = encodeURIComponent;
