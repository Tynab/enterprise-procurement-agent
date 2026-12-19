"use client";
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bot, Loader2, Send, ShieldCheck, Wrench } from "lucide-react";
import { AuthGate } from "../../components/auth-gate";
import { api } from "../../lib/api";
const money=(n:number)=>new Intl.NumberFormat("vi-VN",{style:"currency",currency:"VND",maximumFractionDigits:0}).format(n);

function AgentConsole(){
  const requests=useQuery({queryKey:["requests"],queryFn:api.requests});
  const [requestId,setRequestId]=useState<number|undefined>();
  const [message,setMessage]=useState("Hãy tóm tắt trạng thái, các rủi ro và bước tiếp theo cho yêu cầu này.");
  const ask=useMutation({mutationFn:()=>api.askAgent(requestId!,message)});
  const selected=requests.data?.find((request)=>request.id===requestId);
  return <>
    <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="eyebrow">OpenAI tool-calling copilot</p><h1 className="text-3xl font-bold tracking-tight">AI Procurement Agent</h1><p className="mt-2 text-sm text-slate-500">Phân tích hồ sơ mua sắm, scorecard và workflow bằng dữ liệu mà bạn được phép xem.</p></div><div className="flex items-center gap-2 rounded-full bg-emerald-50 px-4 py-2 text-sm font-bold text-emerald-700"><ShieldCheck size={17}/> Read-only & human-governed</div></div>
    <div className="mt-7 grid gap-6 lg:grid-cols-[0.9fr_1.4fr]"><section className="shell-card p-6"><h2 className="font-bold">Chọn purchase request</h2><p className="mt-1 text-sm text-slate-500">Agent chỉ được truy cập đúng request đang chọn.</p><select className="field-input mt-5" value={requestId||""} onChange={event=>setRequestId(Number(event.target.value))}><option value="">Chọn một yêu cầu</option>{requests.data?.map(request=><option key={request.id} value={request.id}>{request.reference} · {request.title}</option>)}</select>{selected&&<div className="mt-5 rounded-xl bg-slate-50 p-4"><p className="font-bold">{selected.title}</p><p className="mt-2 text-sm text-slate-600">{selected.reference} · {money(selected.estimated_amount)}</p><p className="mt-1 text-sm text-slate-600">Trạng thái: <span className="font-bold">{selected.status}</span></p></div>}<div className="mt-6 rounded-xl border border-blue-100 bg-blue-50 p-4 text-sm leading-6 text-blue-950"><b>Guardrails:</b> Agent có thể đọc facts, báo giá và workflow. Agent không thể thay thế policy engine, chọn vendor, phê duyệt hay tạo PR.</div></section>
      <section className="shell-card p-6"><div className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-blue-600 text-white"><Bot size={21}/></span><div><h2 className="font-bold">Hỏi Procurement Agent</h2><p className="text-sm text-slate-500">Ví dụ: “Vendor nào phù hợp nhất và vì sao?”</p></div></div><textarea className="field-input mt-5 min-h-32" value={message} onChange={event=>setMessage(event.target.value)} placeholder="Nhập câu hỏi về purchase request..."/><button className="btn-primary mt-4" disabled={!requestId||ask.isPending||message.trim().length<3} onClick={()=>ask.mutate()}>{ask.isPending?<><Loader2 className="animate-spin" size={17}/>Đang phân tích...</>:<><Send size={17}/>Hỏi Agent</>}</button>{ask.isError&&<div className="mt-5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{(ask.error as any)?.response?.data?.detail||"Không thể gọi AI Agent. Kiểm tra cấu hình OpenAI của backend."}</div>}{ask.data&&<div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-5"><div className="whitespace-pre-wrap leading-7 text-slate-800">{ask.data.answer}</div><div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-200 pt-4 text-xs font-bold text-slate-500"><Wrench size={14}/><span>Tools: {ask.data.tools_used.join(", ")||"Không dùng tool"}</span><span className="ml-auto">Model: {ask.data.model}</span></div></div>}</section></div>
  </>;
}

export default function AgentPage(){return <AuthGate>{()=> <AgentConsole/>}</AuthGate>}
