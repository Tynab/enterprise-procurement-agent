"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowUpRight, CheckCircle2, ClipboardList, Loader2 } from "lucide-react";
import { AuthGate } from "@/components/auth-gate";
import { ErrorNote } from "@/components/error-note";
import { StatusBadge } from "@/components/status-badge";
import { api } from "@/lib/api";
import { money } from "@/lib/format";
import type { User } from "@/lib/types";

function Dashboard({ user }: { user: User }) {
  const { data, isLoading, error } = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });
  if (isLoading) {
    return (
      <div className="shell-card p-8">
        <Loader2 className="animate-spin text-blue-600" />
      </div>
    );
  }
  if (error || !data) return <ErrorNote error={error} fallback="Không tải được dashboard." />;

  const stats = [
    { label: "Open requests", value: data.total_open, icon: ClipboardList, color: "text-blue-600" },
    { label: "Pending approval", value: data.pending_approval, icon: AlertTriangle, color: "text-amber-600" },
    { label: "PR created this month", value: data.pr_created_this_month, icon: CheckCircle2, color: "text-emerald-600" },
    { label: "Needs info rate", value: `${data.policy_exception_rate}%`, icon: ArrowUpRight, color: "text-rose-600" },
  ];

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Operations overview</p>
          <h1 className="text-3xl font-bold tracking-tight">Procurement workspace</h1>
          <p className="mt-2 text-sm text-slate-500">Theo dõi yêu cầu mua sắm và điều phối các bước cần xử lý.</p>
        </div>
        {user.role === "requester" && (
          <Link href="/requests" className="btn-primary">
            Tạo purchase request
          </Link>
        )}
      </div>
      <div className="mt-7 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {stats.map(({ label, value, icon: Icon, color }) => (
          <div className="shell-card p-5" key={label}>
            <Icon className={color} size={20} />
            <p className="mt-6 text-3xl font-bold">{value}</p>
            <p className="mt-1 text-sm text-slate-500">{label}</p>
          </div>
        ))}
      </div>
      <div className="shell-card mt-7 overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <p className="font-bold">Recent purchase requests</p>
            <p className="mt-1 text-sm text-slate-500">Các yêu cầu mới nhất trong phạm vi quyền của bạn.</p>
          </div>
          <Link href="/requests" className="text-sm font-bold text-blue-600">
            Xem tất cả
          </Link>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[650px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-5 py-3">Reference</th>
                <th className="px-5 py-3">Request</th>
                <th className="px-5 py-3">Requester</th>
                <th className="px-5 py-3">Value</th>
                <th className="px-5 py-3">Status</th>
              </tr>
            </thead>
            <tbody>
              {data.recent_requests.length === 0 && (
                <tr>
                  <td className="px-5 py-7 text-slate-500" colSpan={5}>
                    Chưa có yêu cầu nào.
                  </td>
                </tr>
              )}
              {data.recent_requests.map((r) => (
                <tr className="border-t border-slate-100" key={r.id}>
                  <td className="px-5 py-4 font-mono text-xs text-slate-600">
                    <Link href={`/requests?id=${r.id}`} className="text-blue-600 hover:underline">
                      {r.reference}
                    </Link>
                  </td>
                  <td className="px-5 py-4 font-semibold">
                    {r.title}
                    <span className="mt-1 block text-xs font-normal text-slate-500">{r.cost_center}</span>
                  </td>
                  <td className="px-5 py-4">{r.requester_name}</td>
                  <td className="px-5 py-4">{money(r.estimated_amount)}</td>
                  <td className="px-5 py-4">
                    <StatusBadge status={r.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

export default function Page() {
  return <AuthGate>{(user) => <Dashboard user={user} />}</AuthGate>;
}
