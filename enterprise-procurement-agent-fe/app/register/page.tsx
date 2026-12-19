"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { saveSession } from "@/lib/session";

export default function RegisterPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [form, setForm] = useState({ name: "", email: "", department: "Product", password: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const config = useQuery({ queryKey: ["auth-config"], queryFn: api.authConfig, retry: false });
  const disabled = config.data?.allow_registration === false;

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const result = await api.register(form);
      queryClient.clear();
      saveSession(result.access_token, result.user);
      router.push("/");
    } catch (err) {
      setError(errorMessage(err, "Không thể tạo tài khoản. Vui lòng kiểm tra lại thông tin."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="mx-auto max-w-xl px-6 py-16">
      <section className="shell-card p-7">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
          <UserPlus size={20} />
        </div>
        <p className="eyebrow mt-5">Requester onboarding</p>
        <h1 className="mt-1 text-3xl font-bold tracking-tight">Tạo tài khoản</h1>
        {disabled ? (
          <p className="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
            Tổ chức đã tắt tự đăng ký. Vui lòng liên hệ quản trị viên để được cấp tài khoản.
          </p>
        ) : (
          <>
            <p className="mt-2 text-sm text-slate-500">
              Tài khoản mới có quyền Requester. Procurement và Approver được quản trị viên cấp quyền sau khi xác minh.
            </p>
            <form onSubmit={submit} className="mt-6 grid gap-4">
              <label>
                <span className="field-label">Họ và tên</span>
                <input
                  className="field-input"
                  autoComplete="name"
                  minLength={2}
                  maxLength={120}
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  required
                />
              </label>
              <label>
                <span className="field-label">Email công việc</span>
                <input
                  type="email"
                  autoComplete="email"
                  className="field-input"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  required
                />
              </label>
              <label>
                <span className="field-label">Phòng ban</span>
                <input
                  className="field-input"
                  minLength={2}
                  maxLength={80}
                  value={form.department}
                  onChange={(e) => setForm({ ...form, department: e.target.value })}
                  required
                />
              </label>
              <label>
                <span className="field-label">Mật khẩu</span>
                <input
                  type="password"
                  autoComplete="new-password"
                  minLength={10}
                  maxLength={128}
                  className="field-input"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  required
                />
                <span className="mt-1 block text-xs text-slate-500">Ít nhất 10 ký tự.</span>
              </label>
              {error && (
                <p role="alert" className="text-sm font-medium text-red-600">
                  {error}
                </p>
              )}
              <button className="btn-primary mt-2" disabled={loading}>
                {loading ? "Đang tạo tài khoản..." : "Tạo tài khoản Requester"}
              </button>
            </form>
          </>
        )}
        <p className="mt-6 text-center text-sm text-slate-500">
          Đã có tài khoản?{" "}
          <Link href="/login" className="font-bold text-blue-600">
            Đăng nhập
          </Link>
        </p>
      </section>
    </main>
  );
}
