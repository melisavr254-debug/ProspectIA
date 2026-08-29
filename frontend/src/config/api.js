const defaultApiUrl = `${window.location.protocol}//${window.location.hostname}:8000`;

export const API_URL = import.meta.env.VITE_API_URL || defaultApiUrl;
