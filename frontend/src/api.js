export const API = import.meta.env.VITE_API_URL || "";

async function request(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data;
}

export const api = {
  health: () => request("/api/health"),
  orders: () => request("/api/orders"),
  chat: (body) => request("/api/chat", { method: "POST", body: JSON.stringify(body) }),
  approvalPreview: (token) => request(`/api/approval/${token}`),
  approve: (body) => request("/api/approval/approve", {
    method: "POST",
    body: JSON.stringify(body),
  }),
  orderLookup: (order_id) => request("/api/tools/order-lookup", {
    method: "POST",
    body: JSON.stringify({ order_id }),
  }),
  knowledge: () => request("/api/knowledge"),
  evaluations: () => request("/api/evaluations"),
};
