const defaultApiUrl = `${window.location.protocol}//${window.location.hostname}:8000`;

// VITE_API_URL="" (set at build time) means "call the API on the same origin
// as the page", e.g. when a reverse proxy serves both the app and /api/*.
// Only fall back to the dev default when the variable isn't set at all.
const envApiUrl = import.meta.env.VITE_API_URL;

export const API_URL = envApiUrl !== undefined ? envApiUrl : defaultApiUrl;
