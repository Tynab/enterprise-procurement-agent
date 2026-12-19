"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useSessionUser } from "@/lib/use-session";
import type { User } from "@/lib/types";

export function AuthGate({ children }: { children: (user: User) => React.ReactNode }) {
  const router = useRouter();
  const user = useSessionUser();

  useEffect(() => {
    if (user === null) {
      const next = encodeURIComponent(window.location.pathname + window.location.search);
      router.replace(`/login?next=${next}`);
    }
  }, [user, router]);

  if (!user) return <div className="shell-card p-8 text-sm text-slate-500">Đang xác thực phiên làm việc...</div>;
  return <>{children(user)}</>;
}
