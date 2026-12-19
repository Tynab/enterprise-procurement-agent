import axios from "axios";
import { clearSession, getToken } from "./session";
import type { AgentResponse, AuditEvent, Dashboard, PurchaseRequest, Quote, RequestInput, RequestStatus, TokenResponse, User } from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

const client = axios.create({ baseURL: API_URL, timeout: 20_000 });
// The AI agent may call the model several times; give it longer than ordinary requests.
const AGENT_TIMEOUT = 120_000;

client.interceptors.request.use((config) => {
  const token = getToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    const isLogin = String(error?.config?.url ?? "").includes("/auth/login");
    if (error?.response?.status === 401 && !isLogin && typeof window !== "undefined") {
      // The session expired or the token is no longer valid: start over at the sign-in page.
      clearSession();
      if (!window.location.pathname.startsWith("/login")) {
        const next = encodeURIComponent(window.location.pathname + window.location.search);
        // A full page load on purpose: it also drops every cached query from the old session.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.assign(`/login?expired=1&next=${next}`);
      }
    }
    return Promise.reject(error);
  },
);

export type RequestFilters = { status?: RequestStatus; limit?: number; offset?: number };
export type Page<T> = { items: T[]; total: number };

export const api = {
  login: async (email: string, password: string) => (await client.post<TokenResponse>("/auth/login", { email, password })).data,
  register: async (data: { name: string; email: string; password: string; department: string }) =>
    (await client.post<TokenResponse>("/auth/register", data)).data,
  authConfig: async () => (await client.get<{ allow_registration: boolean }>("/auth/config")).data,
  me: async () => (await client.get<User>("/auth/me")).data,
  changePassword: async (currentPassword: string, newPassword: string) =>
    (await client.post<TokenResponse>("/auth/change-password", { current_password: currentPassword, new_password: newPassword })).data,
  dashboard: async () => (await client.get<Dashboard>("/dashboard")).data,
  requests: async (filters: RequestFilters = {}): Promise<Page<PurchaseRequest>> => {
    const response = await client.get<PurchaseRequest[]>("/requests", { params: { limit: 20, ...filters } });
    return { items: response.data, total: Number(response.headers["x-total-count"] ?? response.data.length) };
  },
  request: async (id: number) => (await client.get<PurchaseRequest>(`/requests/${id}`)).data,
  createRequest: async (data: RequestInput) => (await client.post<PurchaseRequest>("/requests", data)).data,
  updateRequest: async (id: number, data: RequestInput) => (await client.put<PurchaseRequest>(`/requests/${id}`, data)).data,
  policyCheck: async (id: number) => (await client.post<PurchaseRequest>(`/requests/${id}/policy-check`)).data,
  quotes: async (id: number) => (await client.post<Quote[]>(`/requests/${id}/quotes`)).data,
  selectQuote: async (id: number, quoteId: number) =>
    (await client.post<PurchaseRequest>(`/requests/${id}/select-quote`, { quote_id: quoteId })).data,
  approve: async (id: number, comment: string) => (await client.post<PurchaseRequest>(`/requests/${id}/approve`, { comment })).data,
  reject: async (id: number, comment: string) => (await client.post<PurchaseRequest>(`/requests/${id}/reject`, { comment })).data,
  audit: async (id: number) => (await client.get<AuditEvent[]>(`/requests/${id}/audit`)).data,
  askAgent: async (id: number, message: string) =>
    (await client.post<AgentResponse>(`/requests/${id}/agent`, { message }, { timeout: AGENT_TIMEOUT })).data,
};
