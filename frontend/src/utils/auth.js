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