import { BadgeCheck, Briefcase, CalendarCheck, CalendarClock, FileText, Inbox, MessageSquarePlus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { DonutChart } from "@/components/Charts";
import { Card, EmptyState, ErrorBox, Field, LoadingBlock, Modal, Notice, PageHeader, SectionTitle, Spinner, StatCard, StatusBadge, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { CATEGORY_LABEL, fmtDate, STATUS } from "@/lib/format";
import type { CaseRecord, Consultation } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

interface Dash {
  verification_status: string; shared_cases: (CaseRecord & { owner: { full_name: string }; include_documents: boolean; shared_at: string })[];
  consultations_by_status: { status: string; count: number }[]; open_requests: number; upcoming: Consultation[]; totals: Record<string, number>;
}
type Note = { id: number; content: string; shared_with_client: boolean; created_at: string };

export default function ProDashboard() {
  const toast = useToast();
  const dash = useAsync(() => api.get<Dash>("/api/dashboard/professional"));
  const cons = useAsync(() => api.get<Consultation[]>("/api/consultations"));
  const [sched, setSched] = useState<Consultation | null>(null);
  const [when, setWhen] = useState("");
  const [notesFor, setNotesFor] = useState<Consultation | null>(null);
  const [notes, setNotes] = useState<Note[]>([]);
  const [note, setNote] = useState({ content: "", shared_with_client: false });
  const [busy, setBusy] = useState(false);
  const d = dash.data;
  const act = async (c: Consultation, action: string, extra: object = {}) => {
    setBusy(true);
    try { await api.post(`/api/consultations/${c.id}/action`, { action, ...extra }); toast("success", `Consultation ${action === "schedule" ? "scheduled" : action + "ed"}`); cons.reload(); dash.reload(); setSched(null); }
    catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  const openNotes = async (c: Consultation) => { setNotesFor(c); setNotes(await api.get<Note[]>(`/api/consultations/${c.id}/notes`)); };
  return (
    <>
      <PageHeader eyebrow="Legal professional workspace" title="Consultations & shared cases" subtitle="Review case summaries clients have explicitly authorised you to see, and manage consultation requests." />
      {dash.error && <ErrorBox message={dash.error} onRetry={dash.reload} />}
      {d && d.verification_status !== "verified" && (
        <Notice tone="gold" className="mb-6"><b>Verification pending.</b> Until an administrator verifies your bar enrolment, clients cannot share cases with you and you cannot accept requests. <Link to="/app/profile" className="link">Submit your details</Link>.</Notice>
      )}
      {!d ? <LoadingBlock rows={4} /> : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Verification" value={<span className="flex items-center gap-2 text-xl capitalize">{d.verification_status === "verified" && <BadgeCheck className="text-teal-300" />}{d.verification_status}</span>} icon={<BadgeCheck size={18} />} />
            <StatCard label="Open requests (any lawyer)" value={d.open_requests} icon={<Inbox size={18} />} tone="gold" />
            <StatCard label="My consultations" value={d.totals.assigned} icon={<CalendarClock size={18} />} tone="sky" hint={`${d.totals.pending} pending`} />
            <StatCard label="Shared cases" value={d.totals.shared_cases} icon={<Briefcase size={18} />} tone="violet" />
          </div>
          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2" pad={false}>
              <div className="card-pad pb-2"><SectionTitle icon={<CalendarClock size={16} />}>Consultation requests</SectionTitle></div>
              {cons.loading && !cons.data ? <div className="p-6"><LoadingBlock /></div> : !cons.data?.length ? <div className="p-6"><EmptyState icon={<CalendarClock />} title="No consultation requests" /></div> : (
                <div className="overflow-x-auto"><table className="table">
                  <thead><tr><th>Client / topic</th><th>Mode</th><th>Status</th><th>When</th><th>Actions</th></tr></thead>
                  <tbody>{cons.data.map((c) => (
                    <tr key={c.id}>
                      <td><div className="font-medium text-white">{c.topic}</div><div className="text-xs text-mist-500">{c.client.full_name}{c.case_id && c.professional ? <> · <Link className="link" to={`/app/professional/cases/${c.case_id}`}>case</Link></> : null}</div></td>
                      <td className="capitalize">{c.preferred_mode.replace("_", " ")}</td><td><StatusBadge status={c.status} /></td>
                      <td className="whitespace-nowrap text-xs">{c.scheduled_at ? fmtDate(c.scheduled_at, true) : "—"}</td>
                      <td><div className="flex flex-wrap gap-1.5">
                        {c.status === "requested" && <><button className="btn-primary btn-sm" disabled={busy} onClick={() => act(c, "accept")}>Accept</button><button className="btn-ghost btn-sm" disabled={busy} onClick={() => act(c, "decline")}>Decline</button></>}
                        {["accepted", "scheduled"].includes(c.status) && c.professional && <button className="btn-ghost btn-sm" onClick={() => { setSched(c); setWhen(""); }}><CalendarCheck size={12} /> {c.status === "scheduled" ? "Reschedule" : "Schedule"}</button>}
                        {c.status === "scheduled" && <button className="btn-ghost btn-sm" onClick={() => act(c, "complete")}>Complete</button>}
                        {c.professional && <button className="btn-ghost btn-sm" onClick={() => openNotes(c)}><FileText size={12} /> Notes</button>}
                      </div></td>
                    </tr>
                  ))}</tbody>
                </table></div>
              )}
            </Card>
            <Card><SectionTitle>Consultations by status</SectionTitle>
              {d.consultations_by_status.length ? <DonutChart data={d.consultations_by_status.map((x) => ({ name: STATUS[x.status]?.label ?? x.status, value: x.count }))} nameKey="name" valueKey="value" height={160} /> : <p className="text-sm text-mist-500">No data yet.</p>}
            </Card>
          </div>
          <Card>
            <SectionTitle icon={<Briefcase size={16} />}>Cases shared with you</SectionTitle>
            {!d.shared_cases.length ? <p className="text-sm text-mist-500">No client has shared a case with you yet.</p> : (
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{d.shared_cases.map((c) => (
                <Link key={c.id} to={`/app/professional/cases/${c.id}`} className="card card-hover p-4">
                  <div className="font-medium text-white">{c.title}</div>
                  <div className="mt-1 text-xs text-mist-500">{c.owner.full_name} · {CATEGORY_LABEL[c.category ?? ""] ?? "General"} · shared {fmtDate(c.shared_at)}</div>
                  <div className="mt-3 flex gap-2"><span className="chip !py-0.5">{c.event_count} events</span><span className="chip !py-0.5">{c.include_documents ? "Documents shared" : "Summary only"}</span></div>
                </Link>
              ))}</div>
            )}
          </Card>
        </div>
      )}
      <Modal open={!!sched} onClose={() => setSched(null)} title="Schedule consultation"
        footer={<><button className="btn-ghost" onClick={() => setSched(null)}>Cancel</button><button className="btn-primary" disabled={!when || busy} onClick={() => act(sched!, "schedule", { scheduled_at: new Date(when).toISOString() })}>{busy && <Spinner />} Confirm</button></>}>
        <Field label="Date & time (your local time)"><input type="datetime-local" className="input" value={when} onChange={(e) => setWhen(e.target.value)} /></Field>
        <p className="mt-2 text-xs text-mist-500">The client is notified and both of you receive a reminder about 24 hours before.</p>
      </Modal>
      <Modal open={!!notesFor} onClose={() => setNotesFor(null)} title={`Consultation notes · ${notesFor?.topic ?? ""}`}>
        <ul className="mb-4 space-y-2">{notes.map((n) => (
          <li key={n.id} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3 text-sm text-mist-200">{n.content}
            <div className="mt-1 text-[11px] text-mist-500">{fmtDate(n.created_at, true)} · {n.shared_with_client ? "shared with client" : "private"}</div></li>
        ))}{!notes.length && <li className="text-sm text-mist-500">No notes yet.</li>}</ul>
        <Field label="Add note"><textarea className="input min-h-[90px]" value={note.content} onChange={(e) => setNote({ ...note, content: e.target.value })} /></Field>
        <div className="mt-3 flex items-center justify-between">
          <label className="flex items-center gap-2 text-sm text-mist-300"><input type="checkbox" className="accent-teal-500" checked={note.shared_with_client} onChange={(e) => setNote({ ...note, shared_with_client: e.target.checked })} /> Share with client</label>
          <button className="btn-primary btn-sm" disabled={!note.content.trim()} onClick={async () => {
            try { await api.post(`/api/consultations/${notesFor!.id}/notes`, note); setNote({ content: "", shared_with_client: false }); setNotes(await api.get(`/api/consultations/${notesFor!.id}/notes`)); } catch (e) { toast("error", (e as Error).message); }
          }}><MessageSquarePlus size={13} /> Add</button>
        </div>
      </Modal>
    </>
  );
}
