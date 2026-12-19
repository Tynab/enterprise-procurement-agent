"use client";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bot, Loader2, Send, ShieldCheck, Wrench } from "lucide-react";
import { AuthGate } from "@/components/auth-gate";
import { ErrorNote } from "@/components/error-note";
import { StatusBadge } from "@/components/status-badge";
import { api } from "@/lib/api";
import { money } from "@/lib/format";

const DEFAULT_QUESTION = "Hãy tóm tắt trạng thái, các rủi ro và bước tiếp theo cho yêu cầu này.";

function AgentConsole() {
  const params = useSearchParams();
  const requests = useQuery({ queryKey: ["requests", { limit: 100 }], queryFn: () => api.requests({ limit: 100 }) });
  const [requestId, setRequestId] = useState<number | undefined>(() => Number(params.get("id")) || undefined);
  const listed = requests.data?.items ?? [];
  // A request opened by link may be older than the 100 listed; fetch it on its own.
  const single = useQuery({
    queryKey: ["request", requestId],
    queryFn: () => api.request(requestId!),
    enabled: Boolean(requestId) && requests.isSuccess && !listed.some((r) => r.id === requestId),
  });
  const options = single.data && !listed.some((r) => r.id === single.data.id) ? [single.data, ...listed] : listed;
  const [message, setMessage] = useState(DEFAULT_QUESTION);
  const ask = useMutation({ mutationFn: (vars: { id: number; message: string }) => api.askAgent(vars.id, vars.message) });
  const selected = options.find((request) => request.id === requestId);
  const canAsk = Boolean(selected) && !ask.isPending && message.trim().length >= 3;

  const submit = () => {
    if (canAsk && requestId) ask.mutate({ id: requestId, message: message.trim() });
  };

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">OpenAI tool-calling copilot</p>
          <h1 className="text-3xl font-bold tracking-tight">AI Procurement Agent</h1>
          <p className="mt-2 text-sm text-slate-500">Phân tích hồ sơ mua sắm, scorecard và workflow bằng dữ liệu mà bạn được phép xem.</p>
        </div>
        <div className="flex items-center gap-2 rounded-full bg-emerald-50 px-4 py-2 text-sm font-bold text-emerald-700">
          <ShieldCheck size={17} /> Read-only & human-governed
        </div>
      </div>
      <div className="mt-7 grid gap-6 lg:grid-cols-[0.9fr_1.4fr]">
        <section className="shell-card p-6">
          <h2 className="font-bold">Chọn purchase request</h2>
          <p className="mt-1 text-sm text-slate-500">Agent chỉ được truy cập đúng request đang chọn.</p>
          <select
            aria-label="Purchase request"
            className="field-input mt-5"
            value={requestId ?? ""}
            onChange={(event) => {
              setRequestId(Number(event.target.value) || undefined);
              ask.reset();
            }}
          >
            <option value="">Chọn một yêu cầu</option>
            {options.map((request) => (
              <option key={request.id} value={request.id}>
                {request.reference} · {request.title}
              </option>
            ))}
          </select>
          <ErrorNote error={requests.error ?? single.error} />
          {selected && (
            <div className="mt-5 rounded-xl bg-slate-50 p-4">
              <p className="font-bold">{selected.title}</p>
              <p className="mt-2 text-sm text-slate-600">
                {selected.reference} · {money(selected.estimated_amount)}
              </p>
              <div className="mt-2">
                <StatusBadge status={selected.status} />
              </div>
            </div>
          )}
          <div className="mt-6 rounded-xl border border-blue-100 bg-blue-50 p-4 text-sm leading-6 text-blue-950">
            <b>Guardrails:</b> Agent có thể đọc facts, báo giá và workflow. Agent không thể thay thế policy engine, chọn vendor, phê duyệt hay
            tạo PR.
          </div>
        </section>
        <section className="shell-card p-6">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-blue-600 text-white">
              <Bot size={21} />
            </span>
            <div>
              <h2 className="font-bold">Hỏi Procurement Agent</h2>
              <p className="text-sm text-slate-500">Ví dụ: “Vendor nào phù hợp nhất và vì sao?”</p>
            </div>
          </div>
          <textarea
            aria-label="Câu hỏi"
            className="field-input mt-5 min-h-32"
            maxLength={3000}
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
                event.preventDefault();
                submit();
              }
            }}
            placeholder="Nhập câu hỏi về purchase request..."
          />
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button className="btn-primary" disabled={!canAsk} onClick={submit}>
              {ask.isPending ? (
                <>
                  <Loader2 className="animate-spin" size={17} />
                  Đang phân tích...
                </>
              ) : (
                <>
                  <Send size={17} />
                  Hỏi Agent
                </>
              )}
            </button>
            <span className="text-xs text-slate-400">Ctrl + Enter để gửi</span>
          </div>
          <ErrorNote error={ask.error} fallback="Không thể gọi AI Agent. Kiểm tra cấu hình OpenAI của backend." />
          {ask.data && (
            <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-5" aria-live="polite">
              <div className="whitespace-pre-wrap leading-7 text-slate-800">{ask.data.answer}</div>
              <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-200 pt-4 text-xs font-bold text-slate-500">
                <Wrench size={14} />
                <span>Tools: {ask.data.tools_used.join(", ") || "Không dùng tool"}</span>
                <span className="ml-auto">Model: {ask.data.model}</span>
              </div>
            </div>
          )}
        </section>
      </div>
    </>
  );
}

export default function AgentPage() {
  return (
    <AuthGate>
      {() => (
        <Suspense fallback={<div className="shell-card p-8 text-sm text-slate-500">Đang tải...</div>}>
          <AgentConsole />
        </Suspense>
      )}
    </AuthGate>
  );
}
