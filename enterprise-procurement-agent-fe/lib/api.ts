import axios from "axios";
import type { AgentResponse, AuditEvent, Dashboard, PurchaseRequest, Quote, User } from "./types";

const client = axios.create({ baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api" });
client.interceptors.request.use((config) => { if (typeof window !== "undefined") { const token = localStorage.getItem("access_token"); if (token) config.headers.Authorization = `Bearer ${token}`; } return config; });
export const api = {
  login: async (email:string,password:string) => (await client.post("/auth/login",{email,password})).data as {access_token:string;user:User},
  register: async (data:{name:string;email:string;password:string;department:string}) => (await client.post("/auth/register",data)).data as {access_token:string;user:User},
  dashboard: async () => (await client.get("/dashboard")).data as Dashboard,
  requests: async () => (await client.get("/requests")).data as PurchaseRequest[],
  request: async (id:number) => (await client.get(`/requests/${id}`)).data as PurchaseRequest,
  createRequest: async (data:Record<string,unknown>) => (await client.post("/requests",data)).data as PurchaseRequest,
  policyCheck: async (id:number) => (await client.post(`/requests/${id}/policy-check`)).data as PurchaseRequest,
  quotes: async (id:number) => (await client.post(`/requests/${id}/quotes`)).data as Quote[],
  selectQuote: async (id:number,quoteId:number) => (await client.post(`/requests/${id}/select-quote`,{quote_id:quoteId})).data as PurchaseRequest,
  approve: async (id:number,comment:string) => (await client.post(`/requests/${id}/approve`,{comment})).data as PurchaseRequest,
  reject: async (id:number,comment:string) => (await client.post(`/requests/${id}/reject`,{comment})).data as PurchaseRequest,
  audit: async (id:number) => (await client.get(`/requests/${id}/audit`)).data as AuditEvent[],
  askAgent: async (id:number,message:string) => (await client.post(`/requests/${id}/agent`,{message})).data as AgentResponse,
};
