import { API_URL } from "../config/api";

export async function login(username,password,rememberMe = false) {
  const response = await fetch(`${API_URL}/api/auth/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      username,
      password,
      remember_me: rememberMe,
    }),
  });

  if (!response.ok) {
    throw new Error("Credenciales inválidas");
  }

  const data = await response.json();

  localStorage.setItem(
    "prospectia_token",
    data.access_token,
  );

  localStorage.setItem(
    "prospectia_username",
    data.username,
  );

  localStorage.setItem(
    "prospectia_role",
    data.role,
  );

  return data;
}

export function getToken() {
  return localStorage.getItem("prospectia_token");
}

export function getUsername() {
  return (
    localStorage.getItem("prospectia_username") || "Setter"
  );
}

export function getRole() {
  return (
    localStorage.getItem("prospectia_role") || "setter"
  );
}

export function logout() {
  localStorage.removeItem("prospectia_token");
  localStorage.removeItem("prospectia_username");
  localStorage.removeItem("prospectia_role");
}

export function isAuthenticated() {
  return !!getToken();
}

// Wraps fetch for every authenticated request. A 401 means the token
// expired or was revoked server-side (get_current_user re-checks
// is_active on every request) — rather than let each screen show its own
// "no se pudo cargar" for what's really a logged-out session, this clears
// storage and sends the browser back to the login page in one place.
//
// It throws (rather than returning a promise that never settles) so any
// caller's own try/finally still runs — e.g. clearing a "downloading..."
// button state — instead of leaving it stuck forever waiting on a
// response that will never arrive. The navigation to /login is already
// under way by the time that happens, so callers don't need to do
// anything with the error beyond letting it fall into whatever catch they
// already have; any message they show is moot within a moment, once the
// redirect takes over.
export async function apiFetch(input, init) {
  const response = await fetch(input, init);

  if (response.status === 401) {
    logout();
    window.location.assign("/login");
    throw new Error("Sesión expirada");
  }

  return response;
}