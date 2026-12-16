import { API_BASE_URL } from './config';

export class ApiError extends Error {
  constructor(message: string, public status?: number, public code?: string, public details?: unknown) {
    super(message);
    this.name = 'ApiError';
  }
}

const TOKEN_KEY = 'nutrifeed.token';
const REFRESH_KEY = 'nutrifeed.refresh';

function read(key: string) { try { return localStorage.getItem(key); } catch { return null; } }
function write(key: string, v: string) { try { localStorage.setItem(key, v); } catch { /* ignore */ } }
function drop(key: string) { try { localStorage.removeItem(key); } catch { /* ignore */ } }

export const tokenStore = {
  get: () => read(TOKEN_KEY),
  getRefresh: () => read(REFRESH_KEY),
  set: (access: string, refresh?: string) => { write(TOKEN_KEY, access); if (refresh) write(REFRESH_KEY, refresh); },
  clear: () => { drop(TOKEN_KEY); drop(REFRESH_KEY); },
};

/** Called when the session can no longer be renewed (refresh token expired or revoked). */
let onAuthLost: (() => void) | null = null;
export function setAuthLostHandler(fn: (() => void) | null) { onAuthLost = fn; }

/** Turns a path returned by the backend (e.g. a signed image path) into a URL the browser can load. */
export function resolveApiUrl(path: string | null | undefined): string | undefined {
  if (!path) return undefined;
  if (/^https?:\/\//.test(path)) return path;
  try { return new URL(path, API_BASE_URL).href; } catch { return path; }
}

/** Reads the backend error format `{"error": {"code", "message", "details"}}`. */
async function toApiError(res: Response): Promise<ApiError> {
  let message = res.statusText;
  let code: string | undefined;
  let details: unknown;
  try {
    const body = await res.json();
    const err = body?.error ?? body;
    if (typeof err?.message === 'string') message = err.message;
    if (typeof err?.code === 'string') code = err.code;
    details = err?.details;
  } catch { /* not JSON */ }
  return new ApiError(message, res.status, code, details);
}

let refreshing: Promise<boolean> | null = null;

/** Exchanges the stored refresh token for a new pair. Concurrent callers share one request. */
function refreshSession(): Promise<boolean> {
  const refresh = tokenStore.getRefresh();
  if (!refresh) return Promise.resolve(false);
  refreshing ??= (async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!res.ok) return false;
      const data = await res.json();
      tokenStore.set(data.access_token, data.refresh_token);
      return true;
    } catch {
      return false;
    } finally {
      setTimeout(() => { refreshing = null; }, 0);
    }
  })();
  return refreshing;
}

type Init = RequestInit & { json?: unknown; auth?: boolean };

/** fetch wrapper for the NutriFeed API: JSON or FormData bodies, Bearer auth, one silent token refresh on 401. */
export async function http<T>(path: string, init: Init = {}): Promise<T> {
  const { json, auth = true, ...rest } = init;
  const send = () => {
    const headers = new Headers(rest.headers);
    const token = auth ? tokenStore.get() : null;
    if (token) headers.set('Authorization', `Bearer ${token}`);
    let body = rest.body;
    if (json !== undefined) {
      headers.set('Content-Type', 'application/json');
      body = JSON.stringify(json);
    }
    return fetch(`${API_BASE_URL}${path}`, { ...rest, headers, body });
  };

  let res: Response;
  try {
    res = await send();
    if (res.status === 401 && auth && tokenStore.getRefresh()) {
      if (await refreshSession()) {
        res = await send();
      } else {
        tokenStore.clear();
        onAuthLost?.();
      }
    }
  } catch {
    throw new ApiError('network', undefined, 'network');
  }
  if (!res.ok) throw await toApiError(res);
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const delay = (ms: number) => new Promise((r) => setTimeout(r, ms));
