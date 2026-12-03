const base = import.meta.env.BASE_URL.replace(/\/$/, '');

/** 依部署路徑（base）組出站內連結，例如 u('/contact/') */
export const u = (path = '/') => `${base}${path.startsWith('/') ? path : `/${path}`}`;
