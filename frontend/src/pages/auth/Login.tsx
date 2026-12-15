import { FlaskConical, LogIn } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ErrorBox, Field, Spinner } from "@/components/ui";
import { homeFor, useAuth } from "@/lib/auth";
import AuthShell from "./AuthShell";

const DEMO = [
  ["Citizen", "citizen@demo.justice-ai.pk"],
  ["Legal professional", "lawyer@demo.justice-ai.pk"],
  ["Complaint officer", "officer@demo.justice-ai.pk"],
  ["Administrator", "admin@demo.justice-ai.pk"],
];

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const submit = async (e?: React.FormEvent, creds?: [string, string]) => {
    e?.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      const u = await login(creds?.[0] ?? email, creds?.[1] ?? password);
      const next = sp.get("next");
      nav(next && next.startsWith("/app") ? next : homeFor(u.role), { replace: true });
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Welcome back" subtitle="Sign in to your JUSTICE AI workspace." footer={<>New here? <Link to="/register" className="link">Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        {err && <ErrorBox message={err} />}
        <Field label="Email"><input className="input" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Password"><input className="input" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        <div className="flex justify-end"><Link to="/forgot-password" className="text-xs text-teal-300 hover:underline">Forgot password?</Link></div>
        <button className="btn-primary w-full py-3" disabled={busy}>{busy ? <Spinner /> : <LogIn size={16} />} Sign in</button>
      </form>
      <div className="mt-8 rounded-2xl border border-gold-500/25 bg-gold-500/[0.05] p-4">
        <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-gold-200"><FlaskConical size={14} /> Demo accounts (sample data) · password Demo@12345</div>
        <div className="grid grid-cols-2 gap-2">
          {DEMO.map(([label, e]) => (
            <button key={e} type="button" disabled={busy} onClick={() => submit(undefined, [e, "Demo@12345"])} className="rounded-lg border border-white/10 bg-ink-950/40 px-3 py-2 text-left text-xs transition hover:border-teal-400/40 hover:bg-white/[0.04]">
              <div className="font-semibold text-white">{label}</div><div className="truncate text-mist-500">{e}</div>
            </button>
          ))}
        </div>
      </div>
    </AuthShell>
  );
}
