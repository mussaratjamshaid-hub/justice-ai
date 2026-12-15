import { CalendarClock, MessageSquare, Plus, Video } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Card, EmptyState, ErrorBox, Field, LoadingBlock, Modal, PageHeader, Spinner, StatusBadge, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import type { CaseRecord, Consultation } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export default function Consultations() {
  const toast = useToast();
  const { data, error, loading, reload } = useAsync(() => api.get<Consultation[]>("/api/consultations"));
  const cases = useAsync(() => api.get<CaseRecord[]>("/api/cases"));
  const pros = useAsync(() => api.get<{ id: number; full_name: string; city: string | null; specializations: string[] }[]>("/api/users/professionals"));
  const [open, setOpen] = useState(false);
  const [notes, setNotes] = useState<{ id: number; items: { id: number; content: string; created_at: string; author: { full_name: string } }[] } | null>(null);
  const [f, setF] = useState({ topic: "", message: "", case_id: "", professional_id: "", preferred_mode: "online", share_case: true, share_documents: false });
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    setBusy(true);
    try {
      await api.post("/api/consultations", { ...f, case_id: f.case_id ? Number(f.case_id) : null, professional_id: f.professional_id ? Number(f.professional_id) : null, share_case: f.share_case && !!f.case_id && !!f.professional_id });
      toast("success", "Consultation requested"); setOpen(false); reload();
    } catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  return (
    <>
      <PageHeader eyebrow="Lawyer consultation" title="Consultations" subtitle="Request time with a verified legal professional and keep track of scheduled meetings."
        actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={16} /> Request consultation</button>} />
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock /> : !data?.length ? <EmptyState icon={<CalendarClock />} title="No consultations yet" text="Prepare your case first, then request a consultation with a verified lawyer." action={<button className="btn-primary" onClick={() => setOpen(true)}>Request consultation</button>} /> : (
        <div className="grid gap-4 lg:grid-cols-2">
          {data.map((c) => (
            <Card key={c.id}>
              <div className="flex items-start justify-between gap-3"><h3 className="font-semibold text-white">{c.topic}</h3><StatusBadge status={c.status} /></div>
              <div className="mt-3 grid gap-2 text-sm text-mist-300">
                <span>Lawyer: <span className="text-white">{c.professional?.full_name ?? "Awaiting a verified lawyer"}</span></span>
                {c.case_title && <span>Case: <Link className="link" to={`/app/cases/${c.case_id}`}>{c.case_title}</Link></span>}
                <span className="flex items-center gap-1.5"><Video size={14} className="text-teal-300" /> {c.preferred_mode.replace("_", " ")}</span>
                {c.scheduled_at && <span className="text-gold-200"><CalendarClock size={14} className="mb-0.5 mr-1 inline" />{fmtDate(c.scheduled_at, true)}</span>}
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <button className="btn-ghost btn-sm" onClick={async () => setNotes({ id: c.id, items: await api.get(`/api/consultations/${c.id}/notes`) })}><MessageSquare size={13} /> Notes from lawyer</button>
                {c.case_id && <Link to={`/app/cases/${c.case_id}`} className="btn-ghost btn-sm">Open briefing</Link>}
                {["requested", "accepted", "scheduled"].includes(c.status) && <button className="btn-danger btn-sm" onClick={async () => { await api.post(`/api/consultations/${c.id}/action`, { action: "cancel" }); toast("success", "Cancelled"); reload(); }}>Cancel</button>}
              </div>
            </Card>
          ))}
        </div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Request a consultation"
        footer={<><button className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button><button className="btn-primary" disabled={busy || f.topic.length < 3} onClick={submit}>{busy && <Spinner />} Send request</button></>}>
        <div className="space-y-4">
          <Field label="Topic"><input className="input" value={f.topic} onChange={(e) => setF({ ...f, topic: e.target.value })} /></Field>
          <Field label="Related case"><select className="input" value={f.case_id} onChange={(e) => setF({ ...f, case_id: e.target.value })}><option value="">None</option>{cases.data?.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}</select></Field>
          <Field label="Verified lawyer"><select className="input" value={f.professional_id} onChange={(e) => setF({ ...f, professional_id: e.target.value })}>
            <option value="">Any available verified lawyer</option>{pros.data?.map((p) => <option key={p.id} value={p.id}>{p.full_name}{p.specializations.length ? ` · ${p.specializations.join(", ")}` : ""}</option>)}</select></Field>
          {f.case_id && f.professional_id && <div className="space-y-2 rounded-xl border border-white/[0.06] p-3 text-sm text-mist-300">
            <label className="flex items-center gap-2"><input type="checkbox" className="accent-teal-500" checked={f.share_case} onChange={(e) => setF({ ...f, share_case: e.target.checked })} /> Share the case summary with this lawyer</label>
            <label className="flex items-center gap-2"><input type="checkbox" className="accent-teal-500" checked={f.share_documents} onChange={(e) => setF({ ...f, share_documents: e.target.checked })} /> Also share documents & evidence</label>
          </div>}
          <Field label="Preferred mode"><select className="input" value={f.preferred_mode} onChange={(e) => setF({ ...f, preferred_mode: e.target.value })}><option value="online">Online</option><option value="in_person">In person</option><option value="phone">Phone</option></select></Field>
          <Field label="Message"><textarea className="input min-h-[90px]" value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} /></Field>
        </div>
      </Modal>
      <Modal open={!!notes} onClose={() => setNotes(null)} title="Notes shared by your lawyer">
        {!notes?.items.length ? <p className="text-sm text-mist-400">No notes have been shared yet.</p> : <ul className="space-y-3">{notes.items.map((n) => (
          <li key={n.id} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3"><p className="text-sm text-mist-200">{n.content}</p><div className="mt-1 text-[11px] text-mist-500">{n.author?.full_name} · {fmtDate(n.created_at, true)}</div></li>
        ))}</ul>}
      </Modal>
    </>
  );
}
