import { Briefcase, CalendarDays, FileStack, Plus, Sparkles } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAiConsent } from "@/components/Consent";
import { Card, DemoDataBadge, EmptyState, ErrorBox, Field, LoadingBlock, Modal, ModeBadge, Notice, PageHeader, Spinner, StatusBadge, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { CATEGORY_LABEL, fmtDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { CaseRecord } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export function NewCaseModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const nav = useNavigate();
  const toast = useToast();
  const ensure = useAiConsent();
  const { lang } = useI18n();
  const [f, setF] = useState({ title: "", situation: "", consent_given: false, generate: true });
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    if (f.generate && !(await ensure())) return;
    setBusy(true);
    try {
      const c = await api.post<CaseRecord>("/api/cases", { ...f, language: lang });
      toast("success", f.generate ? "Preparation workspace generated" : "Case created");
      nav(`/app/cases/${c.id}`);
    } catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={onClose} wide title="New case preparation workspace"
      footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn-primary" disabled={busy || !f.consent_given || f.title.length < 3 || f.situation.length < 20} onClick={submit}>{busy ? <Spinner /> : <Sparkles size={15} />} {f.generate ? "Generate workspace" : "Create"}</button></>}>
      <div className="space-y-4">
        <Field label="Case title"><input className="input" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="e.g. Unpaid salary – ABC Traders" /></Field>
        <Field label="Describe your situation" hint="Include dates, people, organisations, what has happened and what you've tried. The more detail, the better the preparation.">
          <textarea dir="auto" className="input min-h-[220px]" value={f.situation} onChange={(e) => setF({ ...f, situation: e.target.value })} />
        </Field>
        <label className="flex items-center gap-3 text-sm text-mist-300"><input type="checkbox" className="accent-teal-500" checked={f.generate} onChange={(e) => setF({ ...f, generate: e.target.checked })} /> Generate the preparation workspace with AI</label>
        <label className="flex items-start gap-3 rounded-xl border border-teal-400/20 bg-teal-400/[0.05] p-3.5 text-sm text-mist-200">
          <input type="checkbox" className="mt-1 accent-teal-500" checked={f.consent_given} onChange={(e) => setF({ ...f, consent_given: e.target.checked })} />
          I consent to JUSTICE AI storing and processing this sensitive case information. It stays private unless I explicitly share it with a verified lawyer.
        </label>
        <Notice tone="info">The workspace is for preparation only. It is not a legal filing or a professional legal opinion.</Notice>
      </div>
    </Modal>
  );
}

export default function Cases() {
  const [open, setOpen] = useState(false);
  const { data, error, loading, reload } = useAsync(() => api.get<CaseRecord[]>("/api/cases"));
  return (
    <>
      <PageHeader eyebrow="AI case preparation" title="Case workspaces" subtitle="Organise your situation into issues, dates, parties, evidence and questions for a lawyer."
        actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={16} /> New workspace</button>} />
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock /> : data?.length === 0 ? (
        <EmptyState icon={<Briefcase />} title="No case workspaces yet" text="Describe your situation and JUSTICE AI will build an organised preparation workspace you can edit."
          action={<button className="btn-primary" onClick={() => setOpen(true)}><Sparkles size={16} /> Create your first workspace</button>} />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {data?.map((c) => (
            <Link key={c.id} to={`/app/cases/${c.id}`}>
              <Card hover className="h-full">
                <div className="flex items-start justify-between gap-2">
                  <div className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-teal-500/20 to-gold-500/10 text-teal-300 ring-1 ring-white/10"><Briefcase size={18} /></div>
                  <div className="flex gap-1.5">{c.is_demo && <DemoDataBadge />}<StatusBadge status={c.status} /></div>
                </div>
                <h3 className="mt-4 font-display text-lg font-semibold text-white">{c.title}</h3>
                <div className="mt-1 text-xs text-mist-500">{CATEGORY_LABEL[c.category ?? ""] ?? "General"} · updated {fmtDate(c.updated_at)}</div>
                <div className="mt-4 flex flex-wrap items-center gap-3 text-xs text-mist-400">
                  <span className="flex items-center gap-1"><CalendarDays size={13} /> {c.event_count} events</span>
                  <span className="flex items-center gap-1"><FileStack size={13} /> {c.document_count ?? 0} documents</span>
                  <ModeBadge mode={c.ai_mode} />
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}
      <NewCaseModal open={open} onClose={() => setOpen(false)} />
    </>
  );
}
