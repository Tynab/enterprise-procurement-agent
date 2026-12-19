import { Loader2 } from "lucide-react";

export function Spinner({ label = "Đang tải..." }: { label?: string }) {
  return (
    <div role="status" className="shell-card flex items-center gap-3 p-8 text-sm text-slate-500">
      <Loader2 className="animate-spin text-blue-600" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
