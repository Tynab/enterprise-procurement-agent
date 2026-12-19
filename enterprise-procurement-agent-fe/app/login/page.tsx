"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, LockKeyhole } from "lucide-react";
import { api } from "@/lib/api";
import { errorMessage } from "@/lib/errors";
import { saveSession } from "@/lib/session";

const SHOW_DEMO = process.env.NEXT_PUBLIC_SHOW_DEMO_LOGIN === "true";
const DEMO_PASSWORD = "demo-password";
const demos = [
  { label: "Mai Nguyen · Requester", email: "mai.nguyen@acme.local" },
  { label: "Minh Tran · Procurement", email: "minh.tran@acme.local" },
  { label: "Lan Pham · Approver", email: "lan.pham@acme.local" },
];

/** Only follow same-site paths after sign-in, never another origin. */
function safeNext(value: string | null) {
  return value && value.startsWith("/") && !value.startsWith("//") ? value : "/";
}

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const config = useQuery({ queryKey: ["auth-config"], queryFn: api.authConfig, retry: false });

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const result = await api.login(email.trim(), password);
      saveSession(result.access_token, result.user);
      router.push(safeNext(params.get("next")));
    } catch (err) {
      const status = (err as { response?: { status?: number } })?.response?.status;
      setError(status === 401 ? "Email hoặc mật khẩu không chính xác. Vui lòng thử lại." : errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="shell-card p-7">
      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
        <LockKeyhole size={20} />
      </div>
      <h2 className="mt-5 text-2xl font-bold">Đăng nhập</h2>
      <p className="mt-1 text-sm text-slate-500">Dùng tài khoản của tổ chức để truy cập workspace.</p>
      {params.get("expired") && (
        <p className="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">Phiên làm việc đã hết hạn. Vui lòng đăng nhập lại.</p>
      )}
      <form onSubmit={submit} className="mt-6 space-y-4">
        <label className="block">
          <span className="field-label">Email</span>
          <input
            type="email"
            autoComplete="username"
            className="field-input"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </label>
        <label className="block">
          <span className="field-label">Mật khẩu</span>
          <input
            type="password"
            autoComplete="current-password"
            className="field-input"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {error && (
          <p role="alert" className="text-sm font-medium text-red-600">
            {error}
          </p>
        )}
        <button className="btn-primary w-full" disabled={loading}>
          {loading ? (
            "Đang xác thực..."
          ) : (
            <>
              Đăng nhập <ArrowRight size={16} />
            </>
          )}
        </button>
      </form>
      {SHOW_DEMO && (
        <div className="mt-6 rounded-xl border border-dashed border-slate-300 p-4">
          <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Tài khoản demo</p>
          <div className="mt-3 grid gap-2">
            {demos.map((demo) => (
              <button
                key={demo.email}
                type="button"
                className="btn-secondary justify-start"
                onClick={() => {
                  setEmail(demo.email);
                  setPassword(DEMO_PASSWORD);
                }}
              >
                {demo.label}
              </button>
            ))}
          </div>
        </div>
      )}
      {config.data?.allow_registration && (
        <p className="mt-6 text-center text-sm text-slate-500">
          Chưa có tài khoản?{" "}
          <Link href="/register" className="font-bold text-blue-600">
            Đăng ký Requester
          </Link>
        </p>
      )}
    </section>
  );
}

export default function LoginPage() {
  return (
    <main className="mx-auto grid max-w-6xl gap-10 px-6 py-16 lg:grid-cols-[1.1fr_.9fr]">
      <section className="py-10">
        <p className="eyebrow">Secure procurement workflow</p>
        <h1 className="mt-2 text-4xl font-bold tracking-tight text-ink">Mua sắm doanh nghiệp, có kiểm soát từ yêu cầu đến PR.</h1>
        <p className="mt-5 max-w-xl text-lg leading-8 text-slate-600">
          Một workspace duy nhất cho người yêu cầu, đội Procurement và cấp phê duyệt, với policy gates, scorecard và audit trail.
        </p>
        <div className="mt-8 grid gap-3 text-sm text-slate-600">
          <p>✓ Phân quyền theo vai trò nghiệp vụ</p>
          <p>✓ Kiểm tra policy và ngân sách trước khi sourcing</p>
          <p>✓ Mọi quyết định đều truy vết được</p>
        </div>
      </section>
      <Suspense fallback={<section className="shell-card p-7 text-sm text-slate-500">Đang tải...</section>}>
        <LoginForm />
      </Suspense>
    </main>
  );
}
