export const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "https://twiggy-genie-bg8x.onrender.com";

export type Profile = {
  user_id: string;
  name: string;
  email: string;
  city: string;
  address: string;
  diet: "veg" | "jain" | "eggetarian" | "nonveg";
  allergens: string[];
  default_budget: number;
  is_eval_user: boolean;
};

export type CartItem = {
  dish_id: string;
  dish_name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  veg_type?: string | null;
  jain_friendly?: boolean | null;
  allergens?: string[] | null;
};

export type SafetyCheck = {
  check: string;
  passed: boolean;
  detail: string;
};

export type CartView = {
  restaurant_id: string | null;
  restaurant_name: string | null;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  total_amount: number;
  budget: number;
  within_budget: boolean;
  requires_high_value_confirm: boolean;
  eta_minutes: number | null;
  safety_checks: SafetyCheck[];
};

export type PreviewOrder = {
  confirmation_id: string;
  restaurant_id: string;
  restaurant_name: string;
  items: CartItem[];
  delivery_address: string;
  delivery_city: string;
  subtotal: number;
  delivery_fee: number;
  total_amount: number;
  budget: number;
  within_budget: boolean;
  requires_high_value_confirm: boolean;
  eta_minutes: number | null;
  expires_at: string;
  safety_checks: SafetyCheck[];
};

export type OrderResponse = {
  id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: string;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  total_amount: number;
  delivery_address: string;
  delivery_city: string;
  eta_minutes: number | null;
  created_at: string;
};

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("twiggy_token");
}

export function setToken(token: string) {
  localStorage.setItem("twiggy_token", token);
}

export function clearToken() {
  localStorage.removeItem("twiggy_token");
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_URL}${path}`, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg =
      (data?.detail && typeof data.detail === "object"
        ? data.detail.message
        : data?.detail) || `Request failed (${res.status})`;
    throw new Error(String(msg));
  }
  return data as T;
}

export type StreamEvent = {
  event: string;
  data: Record<string, any>;
};

export async function streamChat(
  messages: { role: "user" | "assistant"; content: string }[],
  highValueConfirmedTurn: boolean,
  onEvent: (ev: StreamEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  const token = getToken();
  const res = await fetch(`${API_URL}/api/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({
      messages,
      high_value_confirmed_turn: highValueConfirmedTurn,
    }),
    signal,
  });
  if (!res.ok || !res.body) {
    throw new Error(`Chat request failed (${res.status})`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";
    for (const chunk of chunks) {
      let event = "message";
      let dataLine = "";
      for (const line of chunk.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        if (line.startsWith("data:")) dataLine += line.slice(5).trim();
      }
      if (dataLine) {
        try {
          onEvent({ event, data: JSON.parse(dataLine) });
        } catch {
          // ignore malformed SSE chunk
        }
      }
    }
  }
}
