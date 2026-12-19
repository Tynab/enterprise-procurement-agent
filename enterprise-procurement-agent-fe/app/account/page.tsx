"use client";
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { KeyRound } from "lucide-react";
import { AuthGate } from "@/components/auth-gate";
import { ErrorNote } from "@/components/error-note";
import { api } from "@/lib/api";
import { ROLE_LABELS } from "@/lib/format";
import { saveSession } from "@/lib/session";
import type { User } from "@/lib/types";

function Account({ user }: { user: User }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const change = useMutation({
    mutationFn: () => api.changePassword(current, next),
    onSuccess: (result) => {
      saveSession(result.access_token, result.user);
      setCurrent("");
      setNext("");
      setRepeat("");
    },
  });
  const mismatch = repeat.length > 0 && next !== repeat;

  return (
    <>
      <p className="eyebrow">Account</p>
      <h1 className="text-3xl font-bold tracking-tight">Tài khoản</h1>
      <div className="mt-7 grid gap-6 lg:grid-cols-2">
        <section className="shell-card p-6">
          <h2 className="font-bold">Thông tin</h2>
          <dl className="mt-4 grid grid-cols-[120px_1fr] gap-y-2 text-sm">
            <dt className="text-slate-500">Họ tên</dt>
            <dd className="font-semibold">{user.name}</dd>
            <dt className="text-slate-500">Email</dt>
            <dd className="font-semibold">{user.email}</dd>
            <dt className="text-slate-500">Vai trò</dt>
            <dd className="font-semibold">{ROLE_LABELS[user.role] ?? user.role}</dd>
            <dt className="text-slate-500">Phòng ban</dt>
            <dd className="font-semibold">{user.department}</dd>
          </dl>
          <p className="mt-4 text-xs leading-5 text-slate-500">Vai trò và phòng ban do quản trị viên thay đổi.</p>
        </section>
        <section className="shell-card p-6">
          <div className="flex items-center gap-2">
            <KeyRound size={18} className="text-blue-600" />
            <h2 className="font-bold">Đổi mật khẩu</h2>
          </div>
          <p className="mt-1 text-sm text-slate-500">Các phiên đăng nhập khác trên thiết bị khác sẽ bị đăng xuất.</p>
          <form
            className="mt-5 grid gap-4"
            onSubmit={(event) => {
              event.preventDefault();
              if (!mismatch) change.mutate();
            }}
          >
            <label>
              <span className="field-label">Mật khẩu hiện tại</span>
              <input type="password" autoComplete="current-password" className="field-input" required value={current} onChange={(e) => setCurrent(e.target.value)} />
            </label>
            <label>
              <span className="field-label">Mật khẩu mới</span>
              <input type="password" autoComplete="new-password" minLength={10} maxLength={128} className="field-input" required value={next} onChange={(e) => setNext(e.target.value)} />
              <span className="mt-1 block text-xs text-slate-500">Ít nhất 10 ký tự.</span>
            </label>
            <label>
              <span className="field-label">Nhập lại mật khẩu mới</span>
              <input
                type="password"
                autoComplete="new-password"
                className="field-input"
                required
                aria-invalid={mismatch}
                value={repeat}
                onChange={(e) => setRepeat(e.target.value)}
              />
              {mismatch && <span className="mt-1 block text-xs font-medium text-red-600">Hai mật khẩu chưa khớp.</span>}
            </label>
            <ErrorNote error={change.error} />
            {change.isSuccess && (
              <p role="status" className="rounded-lg bg-emerald-50 px-3 py-2 text-sm font-medium text-emerald-700">
                Đã đổi mật khẩu.
              </p>
            )}
            <button className="btn-primary" disabled={change.isPending || mismatch}>
              {change.isPending ? "Đang lưu..." : "Đổi mật khẩu"}
            </button>
          </form>
        </section>
      </div>
    </>
  );
}

export default function AccountPage() {
  return <AuthGate>{(user) => <Account user={user} />}</AuthGate>;
}
