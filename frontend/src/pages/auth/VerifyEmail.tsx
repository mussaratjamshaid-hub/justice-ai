import { CheckCircle2, XCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import AuthShell from "./AuthShell";

export default function VerifyEmail() {
  const [sp] = useSearchParams();
  const { refresh, user } = useAuth();
  const [state, setState] = useState<"busy" | "ok" | "err">("busy");
  const [msg, setMsg] = useState("");
  const once = useRef(false);
  useEffect(() => {
    if (once.current) return;
    once.current = true;
    api.post<{ message: string }>("/api/auth/verify-email", { token: sp.get("token") ?? "" })
      .then((r) => { setState("ok"); setMsg(r.message); refresh(); })
      .catch((e) => { setState("err"); setMsg(e.message); });
  }, [sp, refresh]);
  return (
    <AuthShell title="Email verification">
      <div className="card card-pad flex flex-col items-center text-center">
        {state === "busy" && <Spinner size={28} className="text-teal-300" />}
        {state === "ok" && <CheckCircle2 size={40} className="text-teal-300" />}
        {state === "err" && <XCircle size={40} className="text-rose-300" />}
        <p className="mt-4 text-sm text-mist-300">{state === "busy" ? "Verifying…" : msg}</p>
        {state !== "busy" && <Link to={user ? "/app" : "/login"} className="btn-primary mt-6">Continue</Link>}
      </div>
    </AuthShell>
  );
}
