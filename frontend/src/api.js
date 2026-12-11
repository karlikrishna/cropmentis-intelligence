// All API calls go through the same origin as the site.
// On Netlify, /api/* is proxied to the FastAPI backend (see netlify.toml),
// and in local development Vite proxies /api to the local backend (see vite.config.js).
// Set VITE_API_BASE to call a different backend directly.
export const API = import.meta.env.VITE_API_BASE || '/api'
