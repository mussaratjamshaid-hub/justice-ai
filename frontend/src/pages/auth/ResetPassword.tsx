import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ErrorBox, Field, Notice, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import AuthShell from "./AuthShell";

export default function ResetPassword() {
  const [sp] = useSearchParams();
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (pw !== pw2) return setErr("Passwords do not match");
    setBusy(true);
    setErr(null);
    try { await api.post("/api/auth/reset-password", { token: sp.get("token"), new_password: pw }); setDone(true); }
    catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <AuthShell title="Choose a new password">
      {done ? (
        <div className="space-y-4"><Notice tone="success">Password updated. You can now sign in.</Notice><Link to="/login" className="btn-primary w-full">Sign in</Link></div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          {err && <ErrorBox message={err} />}
          <Field label="New password" hint="At least 8 characters with uppercase, lowercase and a number."><input className="input" type="password" required value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
          <Field label="Confirm password"><input className="input" type="password" required value={pw2} onChange={(e) => setPw2(e.target.value)} /></Field>
          <button className="btn-primary w-full py-3" disabled={busy}>{busy && <Spinner />} Update password</button>
        </form>
      )}
    </AuthShell>
  );
}
