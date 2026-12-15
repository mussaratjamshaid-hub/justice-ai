import clsx from "clsx";
import { motion } from "framer-motion";
import {
  ArrowLeft, Briefcase, CalendarDays, CalendarPlus, Download, Eye, FileStack, FileUp, Gavel, Link2, ListTree, Lock, Paperclip, Pencil, Plus, Printer,
  RefreshCw, Search, Share2, Sparkles, Table2, Trash2, Users, Wand2,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useAiConsent } from "@/components/Consent";
import { DocumentViewer } from "@/components/DocumentViewer";
import { EditableList, EditableText } from "@/components/Editable";
import {
  Card, Confirm, DemoDataBadge, EmptyState, ErrorBox, Field, List, LoadingBlock, Modal, ModeBadge, Notice, PageHeader, SectionTitle, Spinner, StatusBadge, Tabs,
  VerifyBadge, useToast,
} from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { bytes, CATEGORY_LABEL, fmtDate } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { CaseRecord, Doc, Evidence, TimelineEvent } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

type Tab = "prep" | "timeline" | "evidence" | "documents" | "consult" | "report";
const EV_CATS = ["incident", "communication", "payment", "legal", "document", "meeting", "general"];
const EVIDENCE_CATS = ["document", "photo", "screenshot", "receipt", "correspondence", "witness", "audio_video", "other"];
const CAT_COLOR: Record<string, string> = { incident: "bg-rose-400", communication: "bg-sky-400", payment: "bg-gold-400", legal: "bg-violet-400", document: "bg-teal-400", meeting: "bg-emerald-400", general: "bg-mist-400" };

/* ---------------------------------------------------------------- preparation */
function PrepTab({ c, save, ro }: { c: CaseRecord; save: (p: Partial<CaseRecord>) => Promise<void>; ro: boolean }) {
  const blocks: [keyof CaseRecord, string, boolean?][] = [
    ["main_issues", "Main issues"], ["missing_information", "Missing information checklist"], ["lawyer_questions", "Potential questions for a lawyer", true],
    ["preparation_steps", "Suggested preparation steps", true], ["unresolved_questions", "Unresolved questions requiring professional review"], ["available_documents", "Available supporting documents"],
  ];
  return (
    <div className="grid gap-6 xl:grid-cols-3">
      <div className="space-y-6 xl:col-span-2">
        <Card>
          <SectionTitle icon={<Briefcase size={16} />} action={<ModeBadge mode={c.ai_mode} />}>Case overview</SectionTitle>
          <EditableText value={c.overview ?? ""} placeholder="Generate the workspace or write an overview." readOnly={ro} onSave={(v) => save({ overview: v })} />
          {c.user_edited_at && <p className="mt-3 text-[11px] text-mist-500">Edited by you {fmtDate(c.user_edited_at, true)}</p>}
        </Card>
        <div className="grid gap-6 md:grid-cols-2">
          {blocks.map(([k, label, ordered]) => (
            <Card key={k}>
              <SectionTitle>{label}</SectionTitle>
              <EditableList items={(c[k] as string[]) ?? []} ordered={ordered} readOnly={ro} onSave={(v) => save({ [k]: v } as Partial<CaseRecord>)} />
            </Card>
          ))}
        </div>
      </div>
      <div className="space-y-6">
        <Card>
          <SectionTitle icon={<CalendarDays size={16} />}>Important dates</SectionTitle>
          {c.important_dates?.length ? (
            <ul className="space-y-2.5">{c.important_dates.map((d, i) => (
              <li key={i} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3"><div className="font-mono text-xs text-gold-200">{d.date}</div><div className="mt-0.5 text-sm text-mist-200">{d.description}</div></li>
            ))}</ul>
          ) : <p className="text-sm italic text-mist-500">No dates identified.</p>}
        </Card>
        <Card>
          <SectionTitle icon={<Users size={16} />}>People & organisations</SectionTitle>
          {c.parties?.length ? <ul className="space-y-2">{c.parties.map((p, i) => <li key={i} className="text-sm"><span className="font-medium text-white">{p.name}</span><span className="text-mist-400"> — {p.role}</span></li>)}</ul>
            : <p className="text-sm italic text-mist-500">None identified.</p>}
        </Card>
        <Card>
          <SectionTitle>Your original description</SectionTitle>
          <EditableText value={c.situation ?? ""} readOnly={ro} onSave={(v) => save({ situation: v })} />
        </Card>
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------- timeline */
function EventModal({ ev, caseId, docs, onClose, onSaved }: { ev: Partial<TimelineEvent> | null; caseId: number; docs: Doc[]; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [f, setF] = useState<Partial<TimelineEvent>>(ev ?? {});
  const [busy, setBusy] = useState(false);
  useEffect(() => setF(ev ?? {}), [ev]);
  const save = async () => {
    setBusy(true);
    const body = { title: f.title, event_date: f.event_date || null, date_text: f.date_text || null, description: f.description ?? "", category: f.category ?? "general",
      document_id: f.document_id || null, verification_status: f.verification_status ?? "user_confirmed" };
    try {
      if (f.id) await api.patch(`/api/cases/${caseId}/timeline/${f.id}`, body); else await api.post(`/api/cases/${caseId}/timeline`, body);
      toast("success", "Timeline updated"); onSaved(); onClose();
    } catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  return (
    <Modal open={!!ev} onClose={onClose} title={f.id ? "Edit event" : "Add timeline event"}
      footer={<><button className="btn-ghost" onClick={onClose}>Cancel</button><button className="btn-primary" disabled={busy || !f.title || f.title.length < 2} onClick={save}>{busy && <Spinner />} Save</button></>}>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2"><Field label="Event title"><input className="input" value={f.title ?? ""} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field></div>
        <Field label="Date"><input type="date" className="input" value={f.event_date ?? ""} onChange={(e) => setF({ ...f, event_date: e.target.value })} /></Field>
        <Field label="Or approximate date" hint="e.g. “early March 2025”"><input className="input" value={f.date_text ?? ""} onChange={(e) => setF({ ...f, date_text: e.target.value })} /></Field>
        <Field label="Category"><select className="input" value={f.category ?? "general"} onChange={(e) => setF({ ...f, category: e.target.value })}>{EV_CATS.map((c) => <option key={c} value={c}>{c}</option>)}</select></Field>
        <Field label="Verification status"><select className="input" value={f.verification_status ?? "user_confirmed"} onChange={(e) => setF({ ...f, verification_status: e.target.value as TimelineEvent["verification_status"] })}>
          <option value="unverified">Unverified</option><option value="user_confirmed">Confirmed by me</option><option value="document_supported">Supported by a document</option></select></Field>
        <div className="sm:col-span-2"><Field label="Supporting document"><select className="input" value={f.document_id ?? ""} onChange={(e) => setF({ ...f, document_id: e.target.value ? Number(e.target.value) : null })}>
          <option value="">None</option>{docs.map((d) => <option key={d.id} value={d.id}>{d.original_filename}</option>)}</select></Field></div>
        <div className="sm:col-span-2"><Field label="Description"><textarea dir="auto" className="input min-h-[100px]" value={f.description ?? ""} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field></div>
      </div>
    </Modal>
  );
}

function TimelineTab({ c, reload, ro }: { c: CaseRecord; reload: () => void; ro: boolean }) {
  const toast = useToast();
  const ensure = useAiConsent();
  const [view, setView] = useState<"visual" | "table">("visual");
  const [edit, setEdit] = useState<Partial<TimelineEvent> | null>(null);
  const [del, setDel] = useState<TimelineEvent | null>(null);
  const [busy, setBusy] = useState(false);
  const events = c.events ?? [];
  const docName = (id: number | null) => c.documents?.find((d) => d.id === id)?.original_filename;
  const extract = async () => {
    if (!(await ensure())) return;
    setBusy(true);
    try { const r = await api.post<{ created: TimelineEvent[]; mode: string }>(`/api/cases/${c.id}/timeline/extract`); toast("success", `${r.created.length} possible event(s) found — review each one`); reload(); }
    catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  return (
    <>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex rounded-xl border border-white/10 p-1">
          {([["visual", <ListTree size={14} key="v" />, "Visual"], ["table", <Table2 size={14} key="t" />, "Table"]] as const).map(([k, ic, l]) => (
            <button key={k} onClick={() => setView(k)} className={clsx("flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs", view === k ? "bg-white/[0.08] text-white" : "text-mist-400")}>{ic}{l}</button>
          ))}
        </div>
        {!ro && <div className="flex gap-2">
          <button className="btn-ghost" onClick={extract} disabled={busy}>{busy ? <Spinner /> : <Wand2 size={15} />} Extract with AI</button>
          <button className="btn-primary" onClick={() => setEdit({ verification_status: "user_confirmed", category: "general" })}><Plus size={15} /> Add event</button>
        </div>}
      </div>
      {events.some((e) => e.verification_status === "unverified") && <Notice tone="warn" className="mb-5">Events marked “Pending verification” were proposed by AI from your text or documents. Confirm, edit or delete each one.</Notice>}
      {events.length === 0 ? <EmptyState icon={<CalendarDays />} title="No events yet" text="Add events manually or let AI extract possible dates from your description and documents." /> : view === "visual" ? (
        <div className="relative pl-8 rtl:pl-0 rtl:pr-8">
          <div className="absolute bottom-2 left-[11px] top-2 w-px bg-gradient-to-b from-teal-400/60 via-white/10 to-gold-400/50 rtl:left-auto rtl:right-[11px]" />
          <div className="space-y-4">
            {events.map((e, i) => (
              <motion.div key={e.id} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.03 }} className="relative">
                <span className={clsx("absolute -left-[27px] top-5 h-3.5 w-3.5 rounded-full ring-4 ring-ink-950 rtl:-right-[27px] rtl:left-auto", CAT_COLOR[e.category] ?? "bg-mist-400")} />
                <Card className={clsx("!p-4", e.verification_status === "unverified" && "border-orange-400/20")}>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="font-mono text-xs text-gold-200">{e.event_date ? fmtDate(e.event_date) : e.date_text || "Undated"}</div>
                      <div className="mt-0.5 font-semibold text-white">{e.title}</div>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="chip !py-0.5 capitalize">{e.category}</span>
                      {e.source === "ai" && <span className="badge border-violet-400/30 bg-violet-400/10 text-violet-200"><Sparkles size={10} /> AI</span>}
                      <VerifyBadge status={e.verification_status === "unverified" ? "pending" : e.verification_status} />
                    </div>
                  </div>
                  {e.description && <p dir="auto" className="mt-2 text-sm text-mist-300">{e.description}</p>}
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                    {e.document_id ? <span className="flex items-center gap-1.5 text-xs text-teal-300"><Paperclip size={12} /> {docName(e.document_id) ?? "Document"}</span> : <span />}
                    {!ro && <div className="flex gap-1">
                      {e.verification_status === "unverified" && <button className="btn-ghost btn-sm" onClick={async () => { await api.patch(`/api/cases/${c.id}/timeline/${e.id}`, { verification_status: "user_confirmed" }); reload(); }}>Confirm</button>}
                      <button className="rounded-lg p-1.5 text-mist-500 hover:bg-white/5 hover:text-white" onClick={() => setEdit(e)} aria-label="Edit"><Pencil size={14} /></button>
                      <button className="rounded-lg p-1.5 text-mist-500 hover:bg-white/5 hover:text-rose-300" onClick={() => setDel(e)} aria-label="Delete"><Trash2 size={14} /></button>
                    </div>}
                  </div>
                </Card>
              </motion.div>
            ))}
          </div>
        </div>
      ) : (
        <div className="card overflow-x-auto"><table className="table">
          <thead><tr><th>Date</th><th>Event</th><th>Category</th><th>Source document</th><th>Verification</th>{!ro && <th />}</tr></thead>
          <tbody>{events.map((e) => (
            <tr key={e.id}>
              <td className="whitespace-nowrap font-mono text-xs text-gold-200">{e.event_date ?? e.date_text ?? "Undated"}</td>
              <td><div className="font-medium text-white">{e.title}</div><div className="line-clamp-2 text-xs text-mist-400">{e.description}</div></td>
              <td className="capitalize">{e.category}</td><td className="text-xs">{docName(e.document_id) ?? "—"}</td>
              <td><VerifyBadge status={e.verification_status === "unverified" ? "pending" : e.verification_status} /></td>
              {!ro && <td><button className="text-mist-500 hover:text-white" onClick={() => setEdit(e)}><Pencil size={14} /></button></td>}
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <EventModal ev={edit} caseId={c.id} docs={c.documents ?? []} onClose={() => setEdit(null)} onSaved={reload} />
      <Confirm open={!!del} onClose={() => setDel(null)} title="Delete event?" danger confirmLabel="Delete" text={del?.title}
        onConfirm={async () => { await api.del(`/api/cases/${c.id}/timeline/${del!.id}`); reload(); }} />
    </>
  );
}

/* ---------------------------------------------------------------- evidence */
function EvidenceTab({ c, reload, ro }: { c: CaseRecord; reload: () => void; ro: boolean }) {
  const toast = useToast();
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [edit, setEdit] = useState<Partial<Evidence> & { document_id?: number | null } | null>(null);
  const [del, setDel] = useState<Evidence | null>(null);
  const [viewer, setViewer] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const items = (c.evidence ?? []).filter((e) => (!cat || e.category === cat) && (!q || `${e.title} ${e.description} ${e.private_notes ?? ""}`.toLowerCase().includes(q.toLowerCase())));
  const save = async () => {
    if (!edit) return;
    setBusy(true);
    const body = { title: edit.title, description: edit.description ?? "", category: edit.category ?? "document", private_notes: edit.private_notes || null,
      document_id: edit.document_id ?? edit.document?.id ?? null, event_ids: edit.event_ids ?? [] };
    try {
      if (edit.id) await api.patch(`/api/cases/${c.id}/evidence/${edit.id}`, body); else await api.post(`/api/cases/${c.id}/evidence`, body);
      toast("success", "Evidence saved"); setEdit(null); reload();
    } catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  const evTitle = (id: number) => c.events?.find((e) => e.id === id)?.title;
  return (
    <>
      <div className="mb-5 flex flex-col gap-2 md:flex-row">
        <div className="relative flex-1"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-mist-500" /><input className="input pl-9" placeholder="Search evidence & notes…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <select className="input md:w-48" value={cat} onChange={(e) => setCat(e.target.value)}><option value="">All types</option>{EVIDENCE_CATS.map((x) => <option key={x} value={x}>{x.replace("_", " / ")}</option>)}</select>
        {!ro && <button className="btn-primary" onClick={() => setEdit({ category: "document", event_ids: [] })}><Plus size={15} /> Add evidence</button>}
      </div>
      {items.length === 0 ? <EmptyState icon={<Gavel />} title="No evidence recorded" text="Record each piece of evidence, link it to an uploaded file and to the timeline events it supports." /> : (
        <div className="grid gap-4 md:grid-cols-2">
          {items.map((e) => (
            <Card key={e.id} className="!p-5">
              <div className="flex items-start justify-between gap-2">
                <div><span className="chip !py-0.5 capitalize">{e.category.replace("_", " / ")}</span><h4 className="mt-2 font-semibold text-white">{e.title}</h4></div>
                {!ro && <div className="flex gap-1"><button className="rounded-lg p-1.5 text-mist-500 hover:text-white" onClick={() => setEdit({ ...e, document_id: e.document?.id ?? null })}><Pencil size={14} /></button>
                  <button className="rounded-lg p-1.5 text-mist-500 hover:text-rose-300" onClick={() => setDel(e)}><Trash2 size={14} /></button></div>}
              </div>
              {e.description && <p className="mt-2 text-sm text-mist-300">{e.description}</p>}
              {e.document && <button onClick={() => setViewer(e.document!.id)} className="mt-3 flex items-center gap-1.5 text-xs text-teal-300 hover:underline"><Paperclip size={12} /> {e.document.original_filename}</button>}
              {e.event_ids.length > 0 && <div className="mt-3 flex flex-wrap gap-1.5">{e.event_ids.map((id) => <span key={id} className="chip !py-0.5"><Link2 size={10} /> {evTitle(id)}</span>)}</div>}
              {e.private_notes && <div className="mt-3 rounded-lg border border-gold-500/20 bg-gold-500/[0.05] p-2.5 text-xs text-gold-100"><Lock size={11} className="mb-0.5 mr-1 inline" /> {e.private_notes}</div>}
              <div className="mt-3 text-[11px] text-mist-500">Added {fmtDate(e.created_at)}</div>
            </Card>
          ))}
        </div>
      )}
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? "Edit evidence" : "Add evidence"}
        footer={<><button className="btn-ghost" onClick={() => setEdit(null)}>Cancel</button><button className="btn-primary" disabled={busy || !edit?.title || edit.title.length < 2} onClick={save}>{busy && <Spinner />} Save</button></>}>
        {edit && <div className="grid gap-4">
          <Field label="Title"><input className="input" value={edit.title ?? ""} onChange={(e) => setEdit({ ...edit, title: e.target.value })} /></Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Type"><select className="input" value={edit.category} onChange={(e) => setEdit({ ...edit, category: e.target.value })}>{EVIDENCE_CATS.map((x) => <option key={x} value={x}>{x.replace("_", " / ")}</option>)}</select></Field>
            <Field label="Linked file"><select className="input" value={edit.document_id ?? ""} onChange={(e) => setEdit({ ...edit, document_id: e.target.value ? Number(e.target.value) : null })}>
              <option value="">None</option>{c.documents?.map((d) => <option key={d.id} value={d.id}>{d.original_filename}</option>)}</select></Field>
          </div>
          <Field label="Description"><textarea className="input min-h-[80px]" value={edit.description ?? ""} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></Field>
          <Field label="Connected timeline events">
            <div className="max-h-40 space-y-1 overflow-y-auto rounded-xl border border-white/10 p-2">
              {c.events?.length ? c.events.map((ev) => (
                <label key={ev.id} className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-white/[0.03]">
                  <input type="checkbox" className="accent-teal-500" checked={edit.event_ids?.includes(ev.id) ?? false}
                    onChange={(e) => setEdit({ ...edit, event_ids: e.target.checked ? [...(edit.event_ids ?? []), ev.id] : (edit.event_ids ?? []).filter((x) => x !== ev.id) })} />
                  <span className="font-mono text-xs text-gold-200">{ev.event_date ?? "—"}</span> <span className="truncate text-mist-200">{ev.title}</span>
                </label>
              )) : <p className="p-2 text-xs text-mist-500">No timeline events yet.</p>}
            </div>
          </Field>
          <Field label="Private notes" hint="Only visible to you – never shared with lawyers."><textarea className="input min-h-[70px]" value={edit.private_notes ?? ""} onChange={(e) => setEdit({ ...edit, private_notes: e.target.value })} /></Field>
        </div>}
      </Modal>
      <Confirm open={!!del} onClose={() => setDel(null)} title="Delete evidence record?" danger confirmLabel="Delete" text="The linked file is kept in your documents."
        onConfirm={async () => { await api.del(`/api/cases/${c.id}/evidence/${del!.id}`); reload(); }} />
      <DocumentViewer docId={viewer} onClose={() => setViewer(null)} readOnly={ro} />
    </>
  );
}

/* ---------------------------------------------------------------- documents */
function DocumentsTab({ c, reload, ro }: { c: CaseRecord; reload: () => void; ro: boolean }) {
  const toast = useToast();
  const ensure = useAiConsent();
  const [viewer, setViewer] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const ref = useRef<HTMLInputElement>(null);
  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    const analyze = await ensure();
    setBusy(true);
    for (const f of Array.from(files)) {
      const fd = new FormData(); fd.append("file", f); fd.append("case_id", String(c.id)); fd.append("analyze", String(analyze));
      try { const d = await api.upload<Doc>("/api/documents", fd); toast("success", `Uploaded ${d.original_filename}`); } catch (e) { toast("error", `${f.name}: ${(e as Error).message}`); }
    }
    setBusy(false); reload();
  };
  return (
    <>
      {!ro && <div className="mb-5 flex justify-end"><button className="btn-primary" onClick={() => ref.current?.click()} disabled={busy}>{busy ? <Spinner /> : <FileUp size={15} />} Upload to this case</button>
        <input ref={ref} type="file" multiple hidden accept=".pdf,.docx,.txt,.jpg,.jpeg,.png" onChange={(e) => upload(e.target.files)} /></div>}
      {!c.documents?.length ? <EmptyState icon={<FileStack />} title={ro ? "Documents not shared" : "No documents in this case"} text={ro ? "The client has not shared documents with you." : "Upload contracts, receipts, letters or screenshots. AI will extract text, dates and clauses."} /> : (
        <div className="card overflow-x-auto"><table className="table">
          <thead><tr><th>File</th><th>Type</th><th>Size</th><th>Uploaded</th><th>AI analysis</th><th /></tr></thead>
          <tbody>{c.documents.map((d) => (
            <tr key={d.id}>
              <td className="max-w-xs"><div className="truncate font-medium text-white">{d.original_filename}</div>{d.analysis?.document_type && <div className="text-xs text-mist-500">{d.analysis.document_type}</div>}</td>
              <td className="text-xs uppercase">{d.original_filename.split(".").pop()}</td><td className="text-xs">{bytes(d.size_bytes)}</td><td className="text-xs">{fmtDate(d.uploaded_at)}</td>
              <td>{d.analysis ? <ModeBadge mode={d.analysis_mode} /> : <span className="text-xs text-mist-500">Not analysed</span>}</td>
              <td><button className="btn-ghost btn-sm" onClick={() => setViewer(d.id)}><Eye size={13} /> Open</button></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <DocumentViewer docId={viewer} onClose={() => setViewer(null)} onChanged={reload} readOnly={ro} />
    </>
  );
}

/* ---------------------------------------------------------------- consultation prep & sharing */
function ConsultTab({ c, reload, ro }: { c: CaseRecord; reload: () => void; ro: boolean }) {
  const toast = useToast();
  const pros = useAsync(() => (ro ? Promise.resolve([]) : api.get<{ id: number; full_name: string; city: string | null; specializations: string[]; is_demo: boolean }[]>("/api/users/professionals")));
  const [share, setShare] = useState({ professional_id: "", include_documents: false });
  const [req, setReq] = useState({ topic: "", message: "", preferred_mode: "online" });
  const [busy, setBusy] = useState<string | null>(null);
  const events = c.events ?? [];
  return (
    <div className="grid gap-6 xl:grid-cols-3">
      <div className="space-y-6 xl:col-span-2">
        <Card>
          <SectionTitle icon={<Gavel size={16} />} action={<button className="btn-gold btn-sm" disabled={busy === "pdf"} onClick={async () => { setBusy("pdf"); await api.download(`/api/cases/${c.id}/briefing.pdf`, `case-${c.id}-briefing.pdf`).catch((e) => toast("error", e.message)); setBusy(null); }}>
            {busy === "pdf" ? <Spinner /> : <Download size={14} />} Export briefing PDF</button>}>Consultation briefing</SectionTitle>
          <Notice tone="gold" className="mb-5">This briefing helps you prepare. It is not a legally valid filing or professional legal opinion.</Notice>
          <div className="space-y-6">
            <div><div className="label">Case briefing</div><p className="text-sm text-mist-200">{c.overview || "Generate the preparation workspace first."}</p></div>
            <div><div className="label">Important facts (your words)</div><p dir="auto" className="whitespace-pre-wrap text-sm text-mist-300">{c.situation}</p></div>
            <div><div className="label">Chronological incident summary</div>
              {events.length ? <ol className="space-y-1.5">{events.map((e) => <li key={e.id} className="flex gap-3 text-sm"><span className="w-24 shrink-0 font-mono text-xs text-gold-200">{e.event_date ?? e.date_text ?? "Undated"}</span><span className="text-mist-200">{e.title}</span>{e.verification_status === "unverified" && <span className="text-[10px] text-orange-300">unverified</span>}</li>)}</ol>
                : <p className="text-sm italic text-mist-500">No timeline events yet.</p>}</div>
            <div className="grid gap-6 md:grid-cols-2">
              <div><div className="label">Questions to ask a lawyer</div><List items={c.lawyer_questions} ordered /></div>
              <div><div className="label">Documents to take</div><List items={[...(c.documents ?? []).map((d) => d.original_filename), ...(c.available_documents ?? [])].filter((v, i, a) => a.indexOf(v) === i)} /></div>
              <div><div className="label">Unresolved concerns</div><List items={c.unresolved_questions} /></div>
              <div><div className="label">Additional information checklist</div><List items={c.missing_information} /></div>
            </div>
          </div>
        </Card>
      </div>
      {!ro && <div className="space-y-6">
        <Card>
          <SectionTitle icon={<CalendarPlus size={16} />}>Request a consultation</SectionTitle>
          <div className="space-y-3">
            <Field label="Topic"><input className="input" value={req.topic} onChange={(e) => setReq({ ...req, topic: e.target.value })} placeholder={c.title} /></Field>
            <Field label="Verified lawyer (optional)"><select className="input" value={share.professional_id} onChange={(e) => setShare({ ...share, professional_id: e.target.value })}>
              <option value="">Any available verified lawyer</option>{pros.data?.map((p) => <option key={p.id} value={p.id}>{p.full_name}{p.city ? ` · ${p.city}` : ""}</option>)}</select></Field>
            <Field label="Preferred mode"><select className="input" value={req.preferred_mode} onChange={(e) => setReq({ ...req, preferred_mode: e.target.value })}><option value="online">Online</option><option value="in_person">In person</option><option value="phone">Phone</option></select></Field>
            <Field label="Message"><textarea className="input min-h-[80px]" value={req.message} onChange={(e) => setReq({ ...req, message: e.target.value })} /></Field>
            <button className="btn-primary w-full" disabled={busy === "req"} onClick={async () => {
              setBusy("req");
              try { await api.post("/api/consultations", { topic: req.topic || c.title, message: req.message, case_id: c.id, professional_id: share.professional_id ? Number(share.professional_id) : null, preferred_mode: req.preferred_mode, share_case: !!share.professional_id, share_documents: share.include_documents });
                toast("success", "Consultation requested"); reload(); } catch (e) { toast("error", (e as Error).message); } finally { setBusy(null); }
            }}>{busy === "req" && <Spinner />} Send request</button>
          </div>
        </Card>
        <Card>
          <SectionTitle icon={<Share2 size={16} />}>Sharing & access</SectionTitle>
          <p className="mb-3 text-xs text-mist-400">Only verified lawyers you choose can see this case. Private evidence notes are never shared. Every access is logged.</p>
          {c.grants?.length ? <ul className="mb-4 space-y-2">{c.grants.map((g) => (
            <li key={g.id} className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-ink-950/40 px-3 py-2 text-sm">
              <span><span className="text-white">{g.grantee.full_name}</span><span className="block text-[11px] text-mist-500">{g.include_documents ? "Summary + documents" : "Summary only"}</span></span>
              <button className="btn-danger btn-sm" onClick={async () => { await api.del(`/api/cases/${c.id}/grants/${g.id}`); toast("success", "Access revoked"); reload(); }}>Revoke</button>
            </li>))}</ul> : <p className="mb-4 text-sm italic text-mist-500">Not shared with anyone.</p>}
          <div className="space-y-3">
            <select className="input" value={share.professional_id} onChange={(e) => setShare({ ...share, professional_id: e.target.value })}>
              <option value="">Choose a verified lawyer…</option>{pros.data?.map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}</select>
            <label className="flex items-center gap-2 text-sm text-mist-300"><input type="checkbox" className="accent-teal-500" checked={share.include_documents} onChange={(e) => setShare({ ...share, include_documents: e.target.checked })} /> Include documents & evidence</label>
            <button className="btn-ghost w-full" disabled={!share.professional_id} onClick={async () => {
              try { await api.post(`/api/cases/${c.id}/grants`, { professional_id: Number(share.professional_id), include_documents: share.include_documents }); toast("success", "Case shared"); reload(); } catch (e) { toast("error", (e as Error).message); }
            }}><Share2 size={15} /> Share case</button>
          </div>
        </Card>
      </div>}
    </div>
  );
}

/* ---------------------------------------------------------------- page */
export default function CaseWorkspace() {
  const { id } = useParams();
  const { user } = useAuth();
  const { lang } = useI18n();
  const toast = useToast();
  const ensure = useAiConsent();
  const [tab, setTab] = useState<Tab>("prep");
  const [busy, setBusy] = useState<string | null>(null);
  const [delOpen, setDelOpen] = useState(false);
  const { data: c, error, loading, reload, setData } = useAsync(() => api.get<CaseRecord>(`/api/cases/${id}`), [id]);
  if (loading && !c) return <LoadingBlock rows={6} />;
  if (error || !c) return <ErrorBox message={error ?? "Not found"} onRetry={reload} />;
  const ro = !c.is_owner;
  const save = async (p: Partial<CaseRecord>) => {
    try { setData(await api.patch<CaseRecord>(`/api/cases/${c.id}`, p)); toast("success", "Saved"); } catch (e) { toast("error", (e as Error).message); throw e; }
  };
  const regen = async () => {
    if (!(await ensure())) return;
    setBusy("gen");
    try { setData(await api.post<CaseRecord>(`/api/cases/${c.id}/generate?language=${lang}`)); toast("success", "Preparation workspace regenerated"); } catch (e) { toast("error", (e as Error).message); } finally { setBusy(null); }
  };
  const back = user?.role === "legal_professional" && ro ? "/app/professional" : "/app/cases";
  return (
    <>
      <Link to={back} className="mb-4 inline-flex items-center gap-1.5 text-sm text-mist-400 hover:text-white"><ArrowLeft size={15} /> Back</Link>
      <PageHeader eyebrow={<span className="flex flex-wrap items-center gap-2">Case #{c.id} · {CATEGORY_LABEL[c.category ?? ""] ?? "General"} <StatusBadge status={c.status} />{c.is_demo && <DemoDataBadge />}</span>}
        title={c.title} subtitle={ro ? `Shared with you by ${c.owner?.full_name}. Read-only view; access is logged.` : "Your private preparation workspace. Everything here is editable."}
        actions={!ro ? <>
          <button className="btn-ghost" onClick={regen} disabled={busy === "gen"}>{busy === "gen" ? <Spinner /> : <RefreshCw size={15} />} Regenerate</button>
          <button className="btn-ghost" onClick={() => save({ status: c.status === "active" ? "archived" : "active" })}>{c.status === "active" ? "Archive" : "Reactivate"}</button>
          <button className="btn-danger" onClick={() => setDelOpen(true)}><Trash2 size={15} /></button>
        </> : undefined} />
      <Tabs value={tab} onChange={setTab} tabs={[
        { id: "prep", label: "Preparation" }, { id: "timeline", label: "Timeline", count: c.events?.length ?? 0 }, { id: "evidence", label: "Evidence", count: c.evidence?.length ?? 0 },
        { id: "documents", label: "Documents", count: c.documents?.length ?? 0 }, { id: "consult", label: "Lawyer consultation" }, { id: "report", label: "Report" },
      ]} />
      {tab === "prep" && <PrepTab c={c} save={save} ro={ro} />}
      {tab === "timeline" && <TimelineTab c={c} reload={reload} ro={ro} />}
      {tab === "evidence" && <EvidenceTab c={c} reload={reload} ro={ro} />}
      {tab === "documents" && <DocumentsTab c={c} reload={reload} ro={ro} />}
      {tab === "consult" && <ConsultTab c={c} reload={reload} ro={ro} />}
      {tab === "report" && (
        <Card className="mx-auto max-w-2xl text-center">
          <div className="mx-auto mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-gold-500/25 to-teal-500/15 text-gold-300 ring-1 ring-white/10"><Printer /></div>
          <h3 className="h-display text-2xl">AI legal preparation report</h3>
          <p className="mx-auto mt-2 max-w-md text-sm text-mist-400">Case details, AI summary, timeline, document inventory, questions for a lawyer, general procedural information, references requiring verification and disclaimers.</p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link to={`/app/cases/${c.id}/print`} target="_blank" className="btn-ghost"><Eye size={15} /> Print-friendly view</Link>
            <button className="btn-gold" disabled={busy === "rep"} onClick={async () => { setBusy("rep"); await api.download(`/api/cases/${c.id}/report.pdf`, `case-${c.id}-report.pdf`).catch((e) => toast("error", e.message)); setBusy(null); }}>
              {busy === "rep" ? <Spinner /> : <Download size={15} />} Download PDF</button>
          </div>
        </Card>
      )}
      <Confirm open={delOpen} onClose={() => setDelOpen(false)} title="Delete this case workspace?" danger confirmLabel="Delete permanently"
        text="The workspace, timeline and evidence records will be deleted. Uploaded files remain in your Documents." onConfirm={async () => { await api.del(`/api/cases/${c.id}`); window.location.href = "/app/cases"; }} />
    </>
  );
}
