import { ShieldCheck } from "lucide-react";
import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { User } from "@/lib/types";
import { Modal, Spinner } from "./ui";

const Ctx = createContext<() => Promise<boolean>>(async () => true);
export const useAiConsent = () => useContext(Ctx);

/** Explicit, revocable consent before any sensitive information is sent to the AI engine. */
export function ConsentProvider({ children }: { children: ReactNode }) {
  const { user, setUser } = useAuth();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const resolver = useRef<(v: boolean) => void>();

  const ensure = useCallback(async () => {
    if (user?.profile?.ai_processing_consent) return true;
    setOpen(true);
    return new Promise<boolean>((res) => (resolver.current = res));
  }, [user]);

  const finish = (v: boolean) => {
    setOpen(false);
    resolver.current?.(v);
  };
  const accept = async () => {
    setBusy(true);
    try {
      setUser(await api.patch<User>("/api/users/me", { ai_processing_consent: true }));
      finish(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Ctx.Provider value={ensure}>
      {children}
      <Modal open={open} onClose={() => finish(false)} title="Consent to AI processing"
        footer={<><button className="btn-ghost" onClick={() => finish(false)}>Not now</button><button className="btn-primary" onClick={accept} disabled={busy}>{busy && <Spinner />} I consent</button></>}>
        <div className="flex gap-3">
          <ShieldCheck className="mt-1 shrink-0 text-teal-300" />
          <div className="space-y-3 text-sm leading-relaxed text-mist-300">
            <p>To answer questions, analyse documents and prepare your case, JUSTICE AI sends the text you provide to its AI engine (Google Gemini when enabled) through our secure server. Your files are never exposed to the browser of anyone else.</p>
            <ul className="list-disc space-y-1 pl-5">
              <li>Only share what is needed. Avoid CNIC numbers and bank passwords.</li>
              <li>AI output is general information, not legal advice, and may contain mistakes.</li>
              <li>You can withdraw consent at any time in Profile &amp; privacy, and delete your data.</li>
            </ul>
          </div>
        </div>
      </Modal>
    </Ctx.Provider>
  );
}
