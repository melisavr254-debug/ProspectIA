import { API_URL } from "../config/api";

export async function login(username, password) {
  const response = await fetch(`${API_URL}/api/auth/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      username,
      password,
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

  return data;
}

export function getToken() {
  return localStorage.getItem(
    "prospectia_token",
  );
}

export function logout() {
  localStorage.removeItem(
    "prospectia_token",
  );
}

export function isAuthenticated() {
  return !!getToken();
}
