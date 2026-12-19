import clsx from "clsx";
import { statusLabel } from "@/lib/format";

export function StatusBadge({ status }: { status: string }) {
  const tone =
    status === "pr_created"
      ? "bg-emerald-50 text-emerald-700"
      : status === "rejected" || status === "needs_info"
        ? "bg-red-50 text-red-700"
        : status === "pending_approval"
          ? "bg-amber-50 text-amber-700"
          : "bg-blue-50 text-blue-700";
  return <span className={clsx("inline-flex whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-bold", tone)}>{statusLabel(status)}</span>;
}
