export type Filters = {
  period?: "this_week" | "last_week" | "this_month" | "custom" | "all_time";
  start?: string;
  end?: string;
  category?: string;
  currency?: string;
  min_amount?: string;
  max_amount?: string;
  search?: string;
};
export type Expense = {
  id: number;
  name: string;
  amount_minor: number;
  currency: string;
  category: string;
  description: string;
  expense_date: string;
  legacy_category: string | null;
};
export type ExpenseInput = {
  name: string;
  amount: string;
  currency: string;
  category: string;
  description: string;
  expense_date: string;
};
export type CurrencyStats = {
  total_minor: number;
  count: number;
  average_daily_minor: number | null;
  largest_expense: Expense | null;
  by_category: Record<string, number>;
  trend: { date: string; total_minor: number }[];
  previous_total_minor?: number | null;
  delta_minor?: number | null;
  delta_percent?: number | null;
};
export type Dashboard = {
  current_period: { start: string | null; end: string | null };
  comparison_period: { start: string | null; end: string | null } | null;
  granularity: "day" | "month" | "year";
  by_currency: Record<string, CurrencyStats>;
};
export type History = {
  expenses: Expense[];
  total_count: number;
  next_cursor: string | null;
};
export type Insights = {
  source: "model" | "fallback" | "empty";
  bullets: { evidence_id: string; text: string }[];
};
export type Conversation = {
  status: "completed" | "confirmation" | "clarification" | "cancelled";
  tool: string | null;
  arguments: Record<string, unknown> | null;
  data: Record<string, unknown> | unknown[] | boolean | null;
  token: string | null;
  message: string | null;
  defaults: string[] | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  candidates: Record<string, unknown>[] | null;
};
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, init);
  if (!response.ok) {
    const body = await response.text();
    let message = body;
    try {
      const parsed = JSON.parse(body);
      message =
        typeof parsed.detail === "string"
          ? parsed.detail
          : Array.isArray(parsed.detail)
            ? parsed.detail
                .map((item: { msg?: string }) => item.msg ?? "Invalid input")
                .join("; ")
            : body;
    } catch {
      /* Keep plain-text server errors. */
    }
    throw new Error(message || `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
const json = (method: string, data: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(data),
});
const query = (filters: object) => {
  const p = new URLSearchParams();
  Object.entries(filters).forEach(([k, v]) => {
    if (v != null && v !== "") p.set(k, String(v));
  });
  const s = p.toString();
  return s ? `?${s}` : "";
};
export const api = {
  dashboard: (filters: Filters = {}, signal?: AbortSignal) =>
    request<Dashboard>(`/expenses/dashboard${query(filters)}`, { signal }),
  history: (
    filters: Filters & {
      order?: "asc" | "desc";
      limit?: number;
      cursor?: string;
    } = {},
    signal?: AbortSignal,
  ) => request<History>(`/expenses/history${query(filters)}`, { signal }),
  insights: (filters: Filters = {}, signal?: AbortSignal) =>
    request<Insights>("/expenses/insights", {
      ...json("POST", filters),
      signal,
    }),
  get: (id: number) => request<Expense>(`/expenses/${id}`),
  create: (data: ExpenseInput) =>
    request<Expense>("/expenses", json("POST", data)),
  update: (id: number, data: ExpenseInput) =>
    request<Expense>(`/expenses/${id}`, json("PUT", data)),
  remove: (id: number) =>
    request<void>(`/expenses/${id}`, { method: "DELETE" }),
  conversation: (text: string) =>
    request<Conversation>("/conversation", json("POST", { text })),
  confirm: (token: string, cancel = false) =>
    request<Conversation>(
      "/conversation/confirm",
      json("POST", { token, cancel }),
    ),
};
export const categories = [
  "groceries",
  "dining",
  "transport",
  "housing",
  "utilities",
  "health",
  "shopping",
  "entertainment",
  "travel",
  "education",
  "other",
] as const;
export const currencies = ["INR", "USD", "EUR", "GBP"] as const;
