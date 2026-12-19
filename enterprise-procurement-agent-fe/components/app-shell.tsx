"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { Bot, ClipboardList, KeyRound, LayoutDashboard, LogOut, ShieldCheck, UserCheck } from "lucide-react";
import { ROLE_LABELS } from "@/lib/format";
import { clearSession } from "@/lib/session";
import { useSessionUser } from "@/lib/use-session";

const nav = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/requests", label: "Purchase requests", icon: ClipboardList },
  { href: "/agent", label: "AI Procurement Agent", icon: Bot },
  { href: "/approvals", label: "Approvals", icon: UserCheck },
  { href: "/account", label: "Tài khoản", icon: KeyRound },
];

function Brand({ href, subtitle }: { href: string; subtitle: string }) {
  return (
    <Link href={href} className="flex items-center gap-3">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-blue-600 text-white">
        <ShieldCheck size={20} />
      </span>
      <span>
        <b className="block text-sm text-ink">Acme Procurement</b>
        <span className="text-xs text-slate-500">{subtitle}</span>
      </span>
    </Link>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const user = useSessionUser();
  const authPage = path === "/login" || path === "/register";
  const isActive = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));

  const logout = () => {
    clearSession();
    // Drop every cached answer, so the next person on this browser never sees this user's data.
    queryClient.clear();
    router.push("/login");
  };

  if (authPage) {
    return (
      <div className="min-h-screen bg-slate-50">
          <header className="border-b border-slate-200 bg-white">
            <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
              <Brand href="/login" subtitle="Secure operations workspace" />
              <span className="hidden text-xs font-bold text-slate-500 sm:inline">Enterprise Procurement Platform</span>
            </div>
          </header>
          {children}
      </div>
    );
  }

  return (
    <div className="min-h-screen">
        <header className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-6 py-4">
            <Brand href="/" subtitle="Agent Operations Console" />
            <div className="flex items-center gap-3">
              {user && (
                <Link href="/account" className="hidden text-right text-xs leading-4 hover:underline sm:block" title="Tài khoản">
                  <b className="block text-slate-700">{user.name}</b>
                  <span className="text-slate-500">
                    {ROLE_LABELS[user.role] ?? user.role} · {user.department}
                  </span>
                </Link>
              )}
              <button onClick={logout} className="inline-flex items-center gap-2 text-sm font-bold text-slate-600 hover:text-slate-900">
                <LogOut size={16} />
                Sign out
              </button>
            </div>
          </div>
        </header>
        <div className="mx-auto grid max-w-7xl grid-cols-[220px_1fr] gap-7 px-6 py-7 max-md:grid-cols-1">
          <aside className="shell-card h-fit p-3">
            <p className="px-3 py-2 text-[11px] font-bold uppercase tracking-wider text-slate-400">Workspace</p>
            <nav aria-label="Main">
              {nav.map(({ href, label, icon: Icon }) => (
                <Link
                  key={href}
                  href={href}
                  aria-current={isActive(href) ? "page" : undefined}
                  className={`mb-1 flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-semibold ${
                    isActive(href) ? "bg-blue-50 text-blue-700" : "text-slate-600 hover:bg-blue-50 hover:text-blue-700"
                  }`}
                >
                  <Icon size={17} />
                  {label}
                </Link>
              ))}
            </nav>
            <div className="mt-5 rounded-xl bg-slate-50 p-3">
              <p className="text-xs font-bold text-slate-700">Policy v2.4</p>
              <p className="mt-1 text-xs leading-5 text-slate-500">Requester · Procurement · Approver</p>
            </div>
          </aside>
          <section className="min-w-0">{children}</section>
        </div>
    </div>
  );
}
