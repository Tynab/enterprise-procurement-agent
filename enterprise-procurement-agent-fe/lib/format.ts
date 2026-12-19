const vnd = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND", maximumFractionDigits: 0 });

export const money = (value: number) => vnd.format(value);

export const dateTime = (value: string) =>
  new Date(value).toLocaleString("vi-VN", { dateStyle: "short", timeStyle: "short" });

export const STATUS_LABELS: Record<string, string> = {
  draft: "Draft",
  policy_review: "Policy review",
  sourcing: "Sourcing",
  pending_approval: "Pending approval",
  pr_created: "PR created",
  rejected: "Rejected",
  needs_info: "Needs info",
};

export const statusLabel = (status: string) => STATUS_LABELS[status] ?? status;

export const ROLE_LABELS: Record<string, string> = {
  requester: "Requester",
  procurement: "Procurement",
  approver: "Approver",
};
