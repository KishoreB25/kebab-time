import type {
  AuthResponse,
  CartView,
  McpTokenCreated,
  McpTokenSummary,
  OrderView,
  Profile,
} from "./types";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

const TOKEN_KEY = "twiggy_genie_token";
const SESSION_KEY = "twiggy_genie_session_id";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_KEY);
  }
}

export function getStoredSessionId(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(SESSION_KEY);
}

export function setStoredSessionId(sessionId: string | null): void {
  if (typeof window === "undefined") return;
  if (sessionId) {
    window.localStorage.setItem(SESSION_KEY, sessionId);
  } else {
    window.localStorage.removeItem(SESSION_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  { auth = true }: { auth?: boolean } = {}
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (auth) {
    const token = getStoredToken();
    if (!token) {
      throw new ApiError("Not signed in", 401, "UNAUTHORIZED");
    }
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let code: string | undefined;
    try {
      const payload = await res.json();
      message = payload.detail || payload.message || message;
      code = payload.error_code;
    } catch {
      // keep fallback message
    }
    throw new ApiError(message, res.status, code);
  }

  return (await res.json()) as T;
}

export function signup(payload: {
  email: string;
  password: string;
  diet: string;
  allergens: string[];
  budget: number;
  city: string;
  address?: string;
}): Promise<AuthResponse> {
  return apiFetch<AuthResponse>(
    "/api/auth/signup",
    { method: "POST", body: JSON.stringify(payload) },
    { auth: false }
  );
}

export function login(email: string, password: string): Promise<AuthResponse> {
  return apiFetch<AuthResponse>(
    "/api/auth/login",
    { method: "POST", body: JSON.stringify({ email, password }) },
    { auth: false }
  );
}

export function googleLogin(payload: {
  credential: string;
  city: string;
  diet: string;
}): Promise<AuthResponse> {
  return apiFetch<AuthResponse>(
    "/api/auth/google",
    { method: "POST", body: JSON.stringify(payload) },
    { auth: false }
  );
}

export function getProfile(): Promise<Profile> {
  return apiFetch<Profile>("/api/me/profile");
}

export function updateProfile(payload: Partial<Profile>): Promise<Profile> {
  return apiFetch<Profile>("/api/me/profile", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function createMcpToken(): Promise<McpTokenCreated> {
  return apiFetch<McpTokenCreated>("/api/me/mcp-token", { method: "POST" });
}

export function listMcpTokens(): Promise<McpTokenSummary[]> {
  return apiFetch<McpTokenSummary[]>("/api/me/mcp-tokens");
}

export function revokeMcpToken(prefix: string): Promise<{ ok: boolean }> {
  return apiFetch<{ ok: boolean }>(`/api/me/mcp-token/${encodeURIComponent(prefix)}`, {
    method: "DELETE",
  });
}

export interface SuggestionPayload {
  city: string;
  meal_slot: string;
  ist_hour: number;
  weather: { temp_c: number | null; weather_code: number | null; condition: string } | null;
  headline: string;
  chips: string[];
  sample_dishes: Array<{
    dish_id: string;
    name: string;
    restaurant_name: string;
    price: number;
    eta_minutes: number;
  }>;
}

export function getSuggestions(): Promise<SuggestionPayload> {
  return apiFetch<SuggestionPayload>("/api/suggestions");
}

export function getCart(): Promise<CartView> {
  return apiFetch<CartView>("/api/cart");
}

export function getOrders(): Promise<OrderView[]> {
  return apiFetch<OrderView[]>("/api/orders");
}

export function getOrder(orderId: string): Promise<OrderView> {
  return apiFetch<OrderView>(`/api/orders/${encodeURIComponent(orderId)}`);
}

export function getChatSession(
  sessionId: string
): Promise<Array<{ id: number; role: string; content: { text?: string }; created_at: string }>> {
  return apiFetch(`/api/chat/sessions/${encodeURIComponent(sessionId)}`);
}

export async function confirmOrderClick(
  confirmationId: string,
  sessionId: string | null
): Promise<{
  ok: boolean;
  error_code?: string | null;
  message: string;
  order?: Record<string, unknown>;
  cart?: CartView | null;
}> {
  const token = getStoredToken();
  if (!token) throw new ApiError("Not signed in", 401, "UNAUTHORIZED");
  const res = await fetch(`${API_BASE_URL}/api/chat/confirm`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      confirmation_id: confirmationId,
      session_id: sessionId || undefined,
    }),
  });
  const data = await res.json();
  return data;
}

export interface SSEEvent {
  event: string;
  data: Record<string, unknown>;
}

/**
 * Stream POST /api/chat over fetch ReadableStream.
 * WHY: Native EventSource only supports GET and cannot send Authorization bearer headers.
 */
export async function streamChat(
  message: string,
  sessionId: string | null,
  onEvent: (evt: SSEEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new ApiError("Not signed in", 401, "UNAUTHORIZED");

  const res = await fetch(`${API_BASE_URL}/api/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
      Accept: "text/event-stream",
    },
    body: JSON.stringify({
      message,
      session_id: sessionId || undefined,
    }),
    signal,
  });

  if (!res.ok || !res.body) {
    let msg = `Chat stream failed (${res.status})`;
    try {
      const err = await res.json();
      msg = err.detail || err.message || msg;
    } catch {
      // ignore
    }
    throw new ApiError(msg, res.status);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() ?? "";

    for (const chunk of chunks) {
      let eventName = "message";
      let dataRaw = "";
      for (const line of chunk.split("\n")) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataRaw += line.slice(5).trim();
        }
      }
      if (!dataRaw) continue;
      try {
        onEvent({ event: eventName, data: JSON.parse(dataRaw) });
      } catch {
        // skip malformed event frame
      }
    }
  }
}
