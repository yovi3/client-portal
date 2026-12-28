const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8002";
const CLIENT_BASE_URL = import.meta.env.VITE_CLIENT_BASE_URL || window.location.origin;

const getWsBaseUrl = () => {
  if (API_BASE_URL.startsWith("https://")) return API_BASE_URL.replace("https://", "wss://");
  if (API_BASE_URL.startsWith("http://")) return API_BASE_URL.replace("http://", "ws://");
  return API_BASE_URL;
};

const PUBLIC_PAGE_PREFIXES = ["/login", "/u", "/requests", "/invite", "/auth/callback", "/home"];
const NO_REFRESH_PATHS = ["/auth/login", "/auth/refresh", "/auth/logout", "/auth/options"];
const ACTIVITY_KEY = "dssc.lastActivityAt";
const PROACTIVE_REFRESH_MS = 20 * 60_000; // refresh 30-min access JWT before it expires so WebSockets stay warm

let stressHandlerPromise = null;
const getStressHandler = () => {
  if (!import.meta.env.DEV) return null;
  if (!stressHandlerPromise) {
    stressHandlerPromise = import("@/dev/leadsStressData").then((m) => m.maybeServeStressData);
  }
  return stressHandlerPromise;
};

let lastActivityAt = Date.now();
let lastActivityStoredAt = 0;
let lastRefreshedAt = Date.now();
let inflightRefresh = null;

const isOnPublicPage = () => {
  if (typeof window === "undefined") return true;
  const here = window.location.pathname;
  return PUBLIC_PAGE_PREFIXES.some((p) => here === p || here.startsWith(`${p}/`));
};

const markUserActivity = () => {
  const now = Date.now();
  lastActivityAt = now;
  if (now - lastActivityStoredAt >= 15_000) {
    lastActivityStoredAt = now;
    try { localStorage.setItem(ACTIVITY_KEY, String(now)); } catch { /* ignore */ }
  }
};

const isUserRecentlyActive = (windowMs = 5 * 60_000) => {
  let latest = lastActivityAt;
  try {
    const stored = Number(localStorage.getItem(ACTIVITY_KEY)) || 0;
    if (stored > latest) latest = stored;
  } catch { /* ignore */ }
  return Date.now() - latest <= windowMs;
};

// Deduplicated session refresh: concurrent 401s share a single POST /auth/refresh.
const refreshSession = ({ active = true } = {}) => {
  if (inflightRefresh) return inflightRefresh;
  inflightRefresh = fetch(`${API_BASE_URL}/auth/refresh`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ active }),
  })
    .then((res) => {
      if (res.ok) {
        lastRefreshedAt = Date.now();
        return true;
      }
      return false;
    })
    .catch(() => false)
    .finally(() => {
      inflightRefresh = null;
    });
  return inflightRefresh;
};

// Track real user interactions (not background polling) and silently refresh the
// short-lived access cookie while someone is actively using the portal.
if (typeof window !== "undefined") {
  for (const evt of ["pointerdown", "keydown", "wheel", "touchstart", "focus"]) {
    window.addEventListener(evt, markUserActivity, { passive: true });
  }
  setInterval(() => {
    if (document.visibilityState !== "visible" || isOnPublicPage()) return;
    if (!localStorage.getItem("user")) return;
    if (Date.now() - lastRefreshedAt < PROACTIVE_REFRESH_MS) return;
    if (!isUserRecentlyActive(PROACTIVE_REFRESH_MS)) return;
    refreshSession({ active: true });
  }, 60_000);
}

const apiFetch = async (path, options = {}) => {
  if (import.meta.env.DEV) {
    const maybeServe = await getStressHandler();
    const mocked = maybeServe?.(path, options);
    if (mocked) return mocked;
  }

  const { background = false, _retried = false, ...fetchOptions } = options;
  const pathname = path.split("?")[0];
  if (!background && !NO_REFRESH_PATHS.includes(pathname)) {
    markUserActivity();
  }

  const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
  let response = await fetch(url, {
    credentials: "include",
    ...fetchOptions,
  });

  if (pathname === "/auth/login" && response.ok) {
    lastRefreshedAt = Date.now();
    markUserActivity();
  }

  // On 401, silently refresh via the HttpOnly refresh cookie and retry once before
  // forcing sign-out. Background polls never count as user activity on their own.
  if (
    response.status === 401 &&
    !_retried &&
    !NO_REFRESH_PATHS.includes(pathname) &&
    !isOnPublicPage()
  ) {
    const refreshed = await refreshSession({ active: background ? isUserRecentlyActive() : true });
    if (refreshed) {
      response = await fetch(url, {
        credentials: "include",
        ...fetchOptions,
      });
    }
  }

  // Global session-expiry handling: clear local auth state and force login.
  // Pages meant for people without an account (upload links, invites) are left alone.
  if (response.status === 401 && typeof window !== "undefined") {
    localStorage.removeItem("user");
    if (!isOnPublicPage()) {
      window.location.href = "/login";
    }
  }

  return response;
};

export { API_BASE_URL, CLIENT_BASE_URL, getWsBaseUrl, apiFetch, refreshSession };
