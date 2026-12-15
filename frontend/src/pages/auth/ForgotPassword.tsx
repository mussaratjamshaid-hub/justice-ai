import { useState } from "react";
import { Link } from "react-router-dom";
import { ErrorBox, Field, Notice, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import AuthShell from "./AuthShell";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<{ message: string; dev_link?: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try { setDone(await api.post("/api/auth/forgot-password", { email })); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <AuthShell title="Reset your password" subtitle="We'll email you a secure link that expires in one hour." footer={<Link to="/login" className="link">Back to sign in</Link>}>
      {done ? (
        <div className="space-y-4">
          <Notice tone="success">{done.message}</Notice>
          {done.dev_link && <><Notice tone="gold">SMTP is not configured – development-only reset link:</Notice><a className="btn-primary w-full" href={done.dev_link}>Open reset link</a></>}
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          {err && <ErrorBox message={err} />}
          <Field label="Email"><input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <button className="btn-primary w-full py-3" disabled={busy}>{busy && <Spinner />} Send reset link</button>
        </form>
      )}
    </AuthShell>
  );
}
