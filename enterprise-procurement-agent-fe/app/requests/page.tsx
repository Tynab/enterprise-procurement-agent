"use client";
import { Suspense, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Loader2, Plus, ShieldCheck } from "lucide-react";
import { AuthGate } from "@/components/auth-gate";
import { ErrorNote } from "@/components/error-note";
import { EMPTY_REQUEST, RequestForm } from "@/components/request-form";
import { StatusBadge } from "@/components/status-badge";
import { api } from "@/lib/api";
import { dateTime, money } from "@/lib/format";
import type { PurchaseRequest, RequestInput, User } from "@/lib/types";

const DEFAULT_COMMENT = "Đề xuất đáp ứng policy, ngân sách và scorecard.";

function useRefresh(id?: number) {
  const qc = useQueryClient();
  return (updated?: PurchaseRequest) => {
    if (updated) qc.setQueryData(["request", updated.id], updated);
    qc.invalidateQueries({ queryKey: ["requests"] });
    qc.invalidateQueries({ queryKey: ["dashboard"] });
    if (id) {
      qc.invalidateQueries({ queryKey: ["request", id] });
      qc.invalidateQueries({ queryKey: ["audit", id] });
    }
  };
}

function RequestDetail({ id, user, onClose }: { id: number; user: User; onClose: () => void }) {
  const refresh = useRefresh(id);
  const [comment, setComment] = useState(DEFAULT_COMMENT);
  const [editing, setEditing] = useState(false);
  const query = useQuery({ queryKey: ["request", id], queryFn: () => api.request(id) });
  const audit = useQuery({ queryKey: ["audit", id], queryFn: () => api.audit(id) });

  const policy = useMutation({ mutationFn: () => api.policyCheck(id), onSuccess: refresh });
  const quotes = useMutation({ mutationFn: () => api.quotes(id), onSuccess: () => refresh() });
  const select = useMutation({ mutationFn: (quoteId: number) => api.selectQuote(id, quoteId), onSuccess: refresh });
  const approve = useMutation({ mutationFn: () => api.approve(id, comment.trim()), onSuccess: refresh });
  const reject = useMutation({ mutationFn: () => api.reject(id, comment.trim()), onSuccess: refresh });
  const resubmit = useMutation({
    mutationFn: (data: RequestInput) => api.updateRequest(id, data),
    onSuccess: (updated) => {
      refresh(updated);
      setEditing(false);
    },
  });
  const mutations = [policy, quotes, select, approve, reject, resubmit];
  const busy = mutations.some((m) => m.isPending);
  const lastError = mutations.find((m) => m.isError)?.error;

  if (query.isLoading) {
    return (
      <div className="shell-card p-8">
        <Loader2 className="animate-spin text-blue-600" />
      </div>
    );
  }
  if (!query.data) {
    return (
      <div className="shell-card p-6">
        <ErrorNote error={query.error} fallback="Không tìm thấy yêu cầu này." />
        <button onClick={onClose} className="btn-secondary mt-4">
          Quay lại danh sách
        </button>
      </div>
    );
  }

  const item = query.data;
  const canDecide = user.role === "approver" && item.status === "pending_approval";
  const commentOk = comment.trim().length >= 3;

  return (
    <div className="shell-card p-6">
      <div className="flex flex-wrap items-start justify-between gap-5">
        <div className="min-w-0">
          <p className="eyebrow">{item.reference}</p>
          <h2 className="text-2xl font-bold">{item.title}</h2>
          <p className="mt-2 text-sm text-slate-500">
            {item.quantity} units · {item.category} · {item.cost_center} · {item.requester_name}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <StatusBadge status={item.status} />
          <button onClick={onClose} className="btn-secondary">
            Đóng
          </button>
        </div>
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-3">
        <div className="rounded-xl bg-slate-50 p-4">
          <p className="text-xs font-bold uppercase text-slate-500">Estimated</p>
          <p className="mt-1 font-bold">{money(item.estimated_amount)}</p>
        </div>
        <div className="rounded-xl bg-slate-50 p-4">
          <p className="text-xs font-bold uppercase text-slate-500">Budget available</p>
          <p className="mt-1 font-bold">{item.budget_available != null ? money(item.budget_available) : "Chưa kiểm tra"}</p>
        </div>
        <div className="rounded-xl bg-slate-50 p-4">
          <p className="text-xs font-bold uppercase text-slate-500">ERP reference</p>
          <p className="mt-1 font-mono font-bold">{item.pr_number || "Chưa tạo"}</p>
        </div>
      </div>

      <div className="mt-5 rounded-xl border border-blue-100 bg-blue-50 p-4 text-sm text-blue-900">
        <b>Policy result:</b> {item.policy_result || "Chờ Procurement kiểm tra policy và ngân sách."}
      </div>
      <p className="mt-4 whitespace-pre-wrap text-sm leading-6 text-slate-600">
        <b className="text-slate-700">Business justification:</b> {item.business_justification}
      </p>

      <div className="mt-6 flex flex-wrap gap-3">
        {user.role === "procurement" && item.status === "policy_review" && (
          <button className="btn-primary" disabled={busy} onClick={() => policy.mutate()}>
            <ShieldCheck size={16} />
            Run policy check
          </button>
        )}
        {user.role === "procurement" && item.status === "sourcing" && item.quotes.length === 0 && (
          <button className="btn-primary" disabled={busy} onClick={() => quotes.mutate()}>
            Lấy báo giá song song
          </button>
        )}
        {user.role === "requester" && item.requester_id === user.id && item.status === "needs_info" && !editing && (
          <button className="btn-primary" disabled={busy} onClick={() => setEditing(true)}>
            Sửa và gửi lại
          </button>
        )}
      </div>
      <ErrorNote error={lastError} />

      {editing && (
        <div className="mt-6 rounded-xl border border-slate-200 p-5">
          <h3 className="mb-4 font-bold">Cập nhật yêu cầu</h3>
          <RequestForm
            initial={item}
            submitLabel="Gửi lại để kiểm tra policy"
            pending={resubmit.isPending}
            onSubmit={(data) => resubmit.mutate(data)}
            onCancel={() => setEditing(false)}
          />
        </div>
      )}

      {item.quotes.length > 0 && (
        <div className="mt-7">
          <h3 className="font-bold">Vendor scorecard</h3>
          <div className="mt-3 grid gap-3 md:grid-cols-3">
            {item.quotes.map((q) => (
              <div key={q.id} className={`rounded-xl border p-4 ${q.is_selected ? "border-emerald-400 bg-emerald-50" : "border-slate-200"}`}>
                <p className="font-bold">{q.vendor_name}</p>
                <p className="mt-2 text-xl font-bold">{money(q.total_amount)}</p>
                <p className="mt-1 text-xs text-slate-500">
                  Delivery {q.delivery_days}d · Warranty {q.warranty_months}m · Score {q.score}
                </p>
                <p className="mt-2 text-xs font-bold text-slate-600">Compliance: {q.compliance_status}</p>
                {user.role === "procurement" && item.status === "sourcing" && q.compliance_status === "approved" && (
                  <button className="btn-secondary mt-4 w-full" disabled={busy} onClick={() => select.mutate(q.id)}>
                    Chọn đề xuất
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {canDecide && (
        <div className="mt-7 rounded-xl border border-amber-200 bg-amber-50 p-5">
          <h3 className="font-bold">Human approval required</h3>
          <label className="mt-3 block">
            <span className="field-label">Ghi chú quyết định</span>
            <textarea className="field-input" maxLength={1000} value={comment} onChange={(e) => setComment(e.target.value)} />
          </label>
          <div className="mt-3 flex gap-3">
            <button className="btn-primary" disabled={busy || !commentOk} onClick={() => approve.mutate()}>
              Approve & create PR
            </button>
            <button className="btn-secondary" disabled={busy || !commentOk} onClick={() => reject.mutate()}>
              Reject
            </button>
          </div>
        </div>
      )}

      <div className="mt-7 border-t border-slate-200 pt-5">
        <h3 className="font-bold">Audit trail</h3>
        <ErrorNote error={audit.error} />
        <ol className="mt-3 space-y-2">
          {audit.data?.map((e) => (
            <li className="rounded-lg bg-slate-50 p-3 text-sm" key={e.id}>
              <span className="font-bold text-slate-700">{e.actor_name}</span>
              <span className="mx-2 text-slate-300">·</span>
              {e.message}
              <span className="mt-1 block text-xs text-slate-400">{dateTime(e.created_at)}</span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}

function Requests({ user }: { user: User }) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const refresh = useRefresh();
  const selectedId = Number(params.get("id")) || null;
  const [showForm, setShowForm] = useState(false);
  const list = useQuery({ queryKey: ["requests"], queryFn: api.requests });

  const open = (id: number | null) => router.push(id ? `${pathname}?id=${id}` : pathname);
  const create = useMutation({
    mutationFn: (data: RequestInput) => api.createRequest(data),
    onSuccess: (created) => {
      refresh(created);
      setShowForm(false);
      open(created.id);
    },
  });

  if (selectedId) return <RequestDetail key={selectedId} id={selectedId} user={user} onClose={() => open(null)} />;

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Request management</p>
          <h1 className="text-3xl font-bold tracking-tight">Purchase requests</h1>
          <p className="mt-2 text-sm text-slate-500">Tạo, theo dõi và xử lý các yêu cầu mua sắm theo vai trò.</p>
        </div>
        {user.role === "requester" && (
          <button className="btn-primary" onClick={() => setShowForm(!showForm)}>
            <Plus size={16} />
            New request
          </button>
        )}
      </div>

      {showForm && (
        <div className="shell-card mt-6 p-5">
          <RequestForm
            initial={EMPTY_REQUEST}
            submitLabel="Submit for policy review"
            pending={create.isPending}
            onSubmit={(data) => create.mutate(data)}
            onCancel={() => setShowForm(false)}
          >
            <ErrorNote error={create.error} />
          </RequestForm>
        </div>
      )}

      <div className="shell-card mt-6 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-5 py-3">Reference</th>
                <th className="px-5 py-3">Title</th>
                <th className="px-5 py-3">Requester</th>
                <th className="px-5 py-3">Value</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {list.isLoading ? (
                <tr>
                  <td className="px-5 py-7" colSpan={6}>
                    Loading...
                  </td>
                </tr>
              ) : list.isError ? (
                <tr>
                  <td className="px-5 py-4" colSpan={6}>
                    <ErrorNote error={list.error} />
                  </td>
                </tr>
              ) : list.data?.length === 0 ? (
                <tr>
                  <td className="px-5 py-7 text-slate-500" colSpan={6}>
                    Chưa có yêu cầu nào.
                  </td>
                </tr>
              ) : (
                list.data?.map((r) => (
                  <tr className="border-t border-slate-100" key={r.id}>
                    <td className="px-5 py-4 font-mono text-xs">{r.reference}</td>
                    <td className="px-5 py-4 font-semibold">
                      {r.title}
                      <span className="mt-1 block text-xs font-normal text-slate-500">
                        {r.category} · {r.cost_center}
                      </span>
                    </td>
                    <td className="px-5 py-4">{r.requester_name}</td>
                    <td className="px-5 py-4">{money(r.estimated_amount)}</td>
                    <td className="px-5 py-4">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="px-5 py-4">
                      <button className="inline-flex items-center gap-1 text-sm font-bold text-blue-600" onClick={() => open(r.id)}>
                        Open <ChevronRight size={15} />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

export default function RequestsPage() {
  return (
    <AuthGate>
      {(user) => (
        <Suspense fallback={<div className="shell-card p-8 text-sm text-slate-500">Đang tải...</div>}>
          <Requests user={user} />
        </Suspense>
      )}
    </AuthGate>
  );
}
