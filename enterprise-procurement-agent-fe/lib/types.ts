export type Role = "requester" | "procurement" | "approver";
export type RequestStatus = "draft" | "policy_review" | "sourcing" | "pending_approval" | "pr_created" | "rejected" | "needs_info";

export type User = { id: number; name: string; email: string; role: Role; department: string };

export type Quote = {
  id: number;
  vendor_name: string;
  total_amount: number;
  delivery_days: number;
  warranty_months: number;
  compliance_status: string;
  score: number;
  is_selected: boolean;
};

export type PurchaseRequest = {
  id: number;
  reference: string;
  title: string;
  category: string;
  quantity: number;
  estimated_amount: number;
  currency: string;
  cost_center: string;
  business_justification: string;
  status: RequestStatus;
  policy_result: string | null;
  budget_available: number | null;
  pr_number: string | null;
  requester_id: number;
  requester_name: string;
  created_at: string;
  updated_at: string;
  quotes: Quote[];
};

export type RequestInput = Pick<
  PurchaseRequest,
  "title" | "category" | "quantity" | "estimated_amount" | "cost_center" | "business_justification"
>;

export type AuditEvent = { id: number; event_type: string; message: string; created_at: string; actor_name: string | null };
export type AgentResponse = { answer: string; model: string; tools_used: string[] };
export type Dashboard = {
  total_open: number;
  pending_approval: number;
  pr_created_this_month: number;
  policy_exception_rate: number;
  recent_requests: PurchaseRequest[];
};
export type TokenResponse = { access_token: string; user: User };
