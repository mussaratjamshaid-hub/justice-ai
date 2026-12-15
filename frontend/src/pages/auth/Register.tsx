import clsx from "clsx";
import { Briefcase, Check, User as UserIcon } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ErrorBox, Field, Notice, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import AuthShell from "./AuthShell";

const rules = [
  { test: (p: string) => p.length >= 8, label: "8+ characters" },
  { test: (p: string) => /[A-Z]/.test(p), label: "Uppercase letter" },
  { test: (p: string) => /[a-z]/.test(p), label: "Lowercase letter" },
  { test: (p: string) => /\d/.test(p), label: "Number" },
];

export default function Register() {
  const { login } = useAuth();
  const { lang } = useI18n();
  const nav = useNavigate();
  const [f, setF] = useState({ full_name: "", email: "", password: "", role: "citizen", accept_terms: false });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [devLink, setDevLink] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      const r = await api.post<{ dev_link?: string }>("/api/auth/register", { ...f, preferred_language: lang });
      await login(f.email, f.password);
      if (r.dev_link) setDevLink(r.dev_link);
      else nav(f.role === "legal_professional" ? "/app/profile" : "/app");
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (devLink)
    return (
      <AuthShell title="Check your email" subtitle="We've sent you a verification link.">
        <Notice tone="gold">Email delivery (SMTP) is not configured on this server, so here is the development-only verification link.</Notice>
        <a href={devLink} className="btn-primary mt-5 w-full py-3">Verify my email now</a>
        <button className="btn-ghost mt-3 w-full" onClick={() => nav(f.role === "legal_professional" ? "/app/profile" : "/app")}>Skip for now</button>
      </AuthShell>
    );

  return (
    <AuthShell title="Create your account" subtitle="Free for citizens. Legal professionals are verified before receiving professional status."
      footer={<>Already registered? <Link to="/login" className="link">Sign in</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        {err && <ErrorBox message={err} />}
        <div className="grid grid-cols-2 gap-2">
          {[["citizen", "I need help", <UserIcon size={16} key="u" />], ["legal_professional", "I'm a lawyer", <Briefcase size={16} key="b" />]].map(([v, l, ic]) => (
            <button type="button" key={v as string} onClick={() => setF({ ...f, role: v as string })}
              className={clsx("flex items-center gap-2 rounded-xl border px-4 py-3 text-sm transition", f.role === v ? "border-teal-400/50 bg-teal-400/10 text-white" : "border-white/10 text-mist-300 hover:bg-white/[0.03]")}>
              {ic}{l}
            </button>
          ))}
        </div>
        <Field label="Full name"><input className="input" required minLength={2} value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
        <Field label="Email"><input className="input" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
        <Field label="Password">
          <input className="input" type="password" required autoComplete="new-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
          <div className="mt-2 flex flex-wrap gap-1.5">
            {rules.map((r) => (
              <span key={r.label} className={clsx("chip", r.test(f.password) && "border-teal-400/40 text-teal-200")}>{r.test(f.password) && <Check size={11} />}{r.label}</span>
            ))}
          </div>
        </Field>
        <label className="flex items-start gap-3 text-sm text-mist-300">
          <input type="checkbox" className="mt-1 accent-teal-500" checked={f.accept_terms} onChange={(e) => setF({ ...f, accept_terms: e.target.checked })} />
          <span>I understand JUSTICE AI provides general legal information, not legal advice or representation, and I accept the terms and privacy notice.</span>
        </label>
        <button className="btn-primary w-full py-3" disabled={busy || !f.accept_terms || !rules.every((r) => r.test(f.password))}>{busy && <Spinner />} Create account</button>
      </form>
    </AuthShell>
  );
}
