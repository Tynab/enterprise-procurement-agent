"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Clock3, Wallet } from "lucide-react";
import { AuthGate } from "@/components/auth-gate";
import { ErrorNote } from "@/components/error-note";
import { StatusBadge } from "@/components/status-badge";
import { api } from "@/lib/api";
import { money } from "@/lib/format";
import type { User } from "@/lib/types";

function Approvals({ user }: { user: User }) {
  // Ask the API for pending requests only, so none drop off the end of a long list.
  const { data, isLoading, error } = useQuery({
    queryKey: ["requests", { status: "pending_approval" }],
    queryFn: () => api.requests({ status: "pending_approval", limit: 200 }),
  });
  const pending = data?.items ?? [];
  const total = data?.total ?? 0;
  const selectedTotal = pending.reduce((sum, r) => sum + (r.quotes.find((q) => q.is_selected)?.total_amount ?? r.estimated_amount), 0);

  return (
    <>
      <div>
        <p className="eyebrow">Human-in-the-loop</p>
        <h1 className="text-3xl font-bold tracking-tight">Approval queue</h1>
        <p className="mt-2 text-sm text-slate-500">
          {user.role === "approver"
            ? "Các đề xuất Procurement đã chọn đang chờ bạn phê duyệt hoặc từ chối."
            : "Chỉ Approver có thể phê duyệt hoặc từ chối các đề xuất đã được Procurement chọn."}
        </p>
      </div>
      <div className="mt-7 grid gap-4 md:grid-cols-2">
        <div className="shell-card p-5">
          <Clock3 className="text-amber-600" />
          <p className="mt-5 text-3xl font-bold">{total}</p>
          <p className="text-sm text-slate-500">Waiting for decision</p>
        </div>
        <div className="shell-card p-5">
          <Wallet className="text-emerald-600" />
          <p className="mt-5 text-3xl font-bold">{money(selectedTotal)}</p>
          <p className="text-sm text-slate-500">
            Tổng giá trị báo giá đã chọn đang chờ duyệt{total > pending.length ? ` (${pending.length} yêu cầu mới nhất)` : ""}
          </p>
        </div>
      </div>
      <div className="shell-card mt-6 divide-y divide-slate-100">
        {isLoading ? (
          <p className="p-5">Loading...</p>
        ) : error ? (
          <div className="p-5">
            <ErrorNote error={error} />
          </div>
        ) : pending.length === 0 ? (
          <p className="p-5 text-sm text-slate-500">Không có yêu cầu nào đang chờ phê duyệt.</p>
        ) : (
          pending.map((r) => (
            <div className="flex flex-wrap items-center justify-between gap-4 p-5" key={r.id}>
              <div>
                <p className="font-mono text-xs text-slate-500">{r.reference}</p>
                <h2 className="mt-1 font-bold">{r.title}</h2>
                <p className="mt-1 text-sm text-slate-500">
                  {r.requester_name} · {money(r.quotes.find((q) => q.is_selected)?.total_amount ?? r.estimated_amount)}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <StatusBadge status={r.status} />
                <Link href={`/requests?id=${r.id}`} className="btn-primary" aria-label={`Review ${r.reference}`}>
                  Review request
                </Link>
              </div>
            </div>
          ))
        )}
      </div>
    </>
  );
}

export default function ApprovalsPage() {
  return <AuthGate>{(user) => <Approvals user={user} />}</AuthGate>;
}
