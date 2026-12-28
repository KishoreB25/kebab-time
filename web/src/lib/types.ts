export type Diet = "veg" | "jain" | "eggetarian" | "nonveg";

export type Allergen =
  | "peanut"
  | "tree_nut"
  | "dairy"
  | "gluten"
  | "soy"
  | "egg"
  | "shellfish";

export type City =
  | "Bengaluru"
  | "Mumbai"
  | "Delhi"
  | "Hyderabad"
  | "Chennai"
  | "Pune";

export interface Profile {
  diet: Diet;
  allergens: Allergen[];
  budget: number;
  city: City;
  address: string | null;
  lat: number;
  lng: number;
}

export interface AuthResponse {
  token: string;
  expires_at: string;
  profile: Profile;
  is_new_user?: boolean;
}

export interface McpTokenCreated {
  token: string;
  prefix: string;
  expires_at: string;
}

export interface McpTokenSummary {
  prefix: string;
  created_at: string;
  expires_at: string;
  revoked_at: string | null;
}

export interface CartItemView {
  dish_id: string;
  name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  veg_type: string;
  jain_friendly: boolean;
  allergens: string[];
  prep_minutes: number;
}

export interface CartView {
  restaurant_id: string | null;
  restaurant_name: string | null;
  version: number;
  items: CartItemView[];
  item_count: number;
  total: number;
  eta_minutes: number | null;
  max_total: number | null;
  exclude_allergens: string[];
  cart_hash: string;
}

export interface ConfirmationData {
  confirmation_id: string;
  level: number;
  restaurant_id?: string;
  restaurant_name?: string;
  items?: CartItemView[];
  total: number;
  eta_minutes: number;
  address?: string;
  warnings: string[];
  expires_at: string;
}

export interface OrderItemView {
  dish_id: string;
  name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
}

export interface OrderView {
  id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: string;
  total: number;
  eta_minutes: number;
  placed_at: string;
  cancelled_at: string | null;
  items: OrderItemView[];
}

export interface ToolTraceEntry {
  id: string;
  name: string;
  arguments?: Record<string, unknown>;
  result?: Record<string, unknown>;
  duration_ms?: number;
  ok?: boolean;
  error_code?: string | null;
  pending?: boolean;
}

export interface ChatTurnItem {
  id: string;
  role: "user" | "assistant";
  text: string;
  traces?: ToolTraceEntry[];
  confirmation?: ConfirmationData;
  blocked?: { code: string; message: string };
  error?: string;
  meta?: {
    model?: string;
    provider_used?: string;
    tool_calls?: number;
    latency_ms?: number;
  };
}
