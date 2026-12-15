import clsx from "clsx";
import { Download, FilePenLine, FileText, Plus, Save, ScrollText, Trash2 } from "lucide-react";
import { useState } from "react";
import { Confirm, EmptyState, ErrorBox, Field, LoadingBlock, Notice, PageHeader, Spinner, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import type { CaseRecord, Complaint, Draft, DraftTemplate } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

const FIELD_LABELS: Record<string, { label: string; hint?: string; area?: boolean }> = {
  recipient: { label: "Recipient", hint: "Who this is addressed to, e.g. HR Manager, company name" },
  recipient_address: { label: "Recipient address" },
  subject: { label: "Subject" },
  facts: { label: "What happened (facts)", hint: "In date order, in your own words. Only facts you know — nothing is invented for you.", area: true },
  requested_action: { label: "What you are requesting", hint: "e.g. release my outstanding salary and confirm in writing", area: true },
};

export default function Drafts() {
  const toast = useToast();
  const templates = useAsync(() => api.get<{ templates: DraftTemplate[]; notice: string; note: string }>("/api/drafts/templates"));
  const drafts = useAsync(() => api.get<Draft[]>("/api/drafts"));
  const cases = useAsync(() => api.get<CaseRecord[]>("/api/cases"));
  const complaints = useAsync(() => api.get<Complaint[]>("/api/complaints"));
  const [template, setTemplate] = useState("formal_letter");
  const [fields, setFields] = useState<Record<string, string>>({});
  const [caseId, setCaseId] = useState("");
  const [complaintId, setComplaintId] = useState("");
  const [busy, setBusy] = useState(false);
  const [active, setActive] = useState<Draft | null>(null);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [saving, setSaving] = useState(false);
  const [del, setDel] = useState<Draft | null>(null);

  const current = templates.data?.templates.find((t) => t.id === template);
  const dirty = active !== null && (title !== active.title || content !== active.content);

  const open = (d: Draft) => { setActive(d); setTitle(d.title); setContent(d.content); };

  const generate = async () => {
    setBusy(true);
    try {
      const d = await api.post<Draft>("/api/drafts/generate", {
        template, fields,
        case_id: caseId ? Number(caseId) : null,
        complaint_id: complaintId ? Number(complaintId) : null,
      });
      toast("success", "Draft generated — review and edit it before use.");
      await drafts.reload();
      open(d);
    } catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };

  const save = async () => {
    if (!active) return;
    setSaving(true);
    try {
      const d = await api.patch<Draft>(`/api/drafts/${active.id}`, { title, content });
      open(d);
      await drafts.reload();
      toast("success", "Draft saved.");
    } catch (e) { toast("error", (e as Error).message); } finally { setSaving(false); }
  };

  const exportAs = async (ext: "pdf" | "docx") => {
    if (!active) return;
    if (dirty) await save();
    try { await api.download(`/api/drafts/${active.id}/export.${ext}`, `${active.title}.${ext}`); }
    catch (e) { toast("error", (e as Error).message); }
  };

  return (
    <>
      <PageHeader eyebrow="AI document generator" title="Legal document drafts"
        subtitle="Generate editable complaint summaries, formal letters and application drafts from your own information. Drafts contain no invented legal provisions — missing details stay as [placeholders]." />
      <Notice tone="gold" className="mb-6">
        Every draft is marked <strong>“AI-generated draft — for professional review”</strong>. JUSTICE AI is not a lawyer;
        have a qualified legal professional review important documents before you send or file them.
      </Notice>
      {(templates.error || drafts.error) && <ErrorBox message={templates.error ?? drafts.error ?? ""} onRetry={() => { templates.reload(); drafts.reload(); }} />}

      <div className="grid gap-6 xl:grid-cols-[420px_1fr]">
        <div className="space-y-6">
          <section className="card card-pad">
            <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold text-white"><Plus size={16} className="text-teal-300" /> New draft</h3>
            {templates.loading && !templates.data ? <LoadingBlock rows={2} /> : (
              <>
                <div className="mb-4 grid gap-2">
                  {templates.data?.templates.map((t) => (
                    <button key={t.id} onClick={() => setTemplate(t.id)}
                      className={clsx("rounded-xl border p-3.5 text-left transition",
                        template === t.id ? "border-teal-400/50 bg-teal-400/[0.07]" : "border-white/[0.07] bg-ink-950/40 hover:border-white/20")}>
                      <span className="flex items-center gap-2 text-sm font-semibold text-white"><ScrollText size={15} className="text-gold-300" />{t.name}</span>
                      <span className="mt-1 block text-xs leading-relaxed text-mist-400">{t.description}</span>
                    </button>
                  ))}
                </div>
                <div className="space-y-3">
                  {(current?.fields ?? []).map((f) => (
                    <Field key={f} label={FIELD_LABELS[f]?.label ?? f} hint={FIELD_LABELS[f]?.hint}>
                      {FIELD_LABELS[f]?.area
                        ? <textarea dir="auto" rows={4} className="input" value={fields[f] ?? ""}
                            onChange={(e) => setFields({ ...fields, [f]: e.target.value })} />
                        : <input dir="auto" className="input" value={fields[f] ?? ""}
                            onChange={(e) => setFields({ ...fields, [f]: e.target.value })} />}
                    </Field>
                  ))}
                  <Field label="Link a case (optional)" hint="Adds your recorded case details to the draft.">
                    <select className="input" value={caseId} onChange={(e) => setCaseId(e.target.value)}>
                      <option value="">No linked case</option>
                      {(cases.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
                    </select>
                  </Field>
                  <Field label="Link a complaint (optional)" hint="Adds the reference number and recorded details.">
                    <select className="input" value={complaintId} onChange={(e) => setComplaintId(e.target.value)}>
                      <option value="">No linked complaint</option>
                      {(complaints.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.reference_no} — {c.title}</option>)}
                    </select>
                  </Field>
                  <button className="btn-primary w-full" onClick={generate} disabled={busy}>
                    {busy ? <Spinner /> : <FilePenLine size={16} />} Generate draft
                  </button>
                </div>
              </>
            )}
          </section>

          <section className="card card-pad">
            <h3 className="mb-3 text-sm font-semibold text-white">My drafts</h3>
            {drafts.loading && !drafts.data ? <LoadingBlock rows={2} />
              : !drafts.data?.length ? <p className="text-sm text-mist-500">No drafts yet. Generate your first one above.</p>
              : (
                <ul className="space-y-1.5">
                  {drafts.data.map((d) => (
                    <li key={d.id}>
                      <button onClick={() => open(d)}
                        className={clsx("w-full rounded-xl border px-3.5 py-2.5 text-left transition",
                          active?.id === d.id ? "border-teal-400/50 bg-teal-400/[0.07]" : "border-white/[0.06] bg-ink-950/40 hover:border-white/20")}>
                        <span className="block truncate text-sm font-medium text-mist-100">{d.title}</span>
                        <span className="mt-0.5 block text-[11px] capitalize text-mist-500">
                          {d.template.replace(/_/g, " ")} · {fmtDate(d.updated_at ?? d.created_at)}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
          </section>
        </div>

        <section className="card card-pad min-h-[480px]">
          {!active ? (
            <EmptyState icon={<FileText size={26} />} title="No draft open"
              text="Generate a new draft or open one from your list. You can edit every word before exporting." />
          ) : (
            <>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <span className="chip border-gold-400/40 bg-gold-500/10 text-gold-200">AI-generated draft — for professional review</span>
                <div className="flex flex-wrap gap-2">
                  <button className="btn-ghost btn-sm" onClick={() => exportAs("pdf")}><Download size={14} /> PDF</button>
                  <button className="btn-ghost btn-sm" onClick={() => exportAs("docx")}><Download size={14} /> DOCX</button>
                  <button className="btn-danger btn-sm" onClick={() => setDel(active)}><Trash2 size={14} /> Delete</button>
                  <button className="btn-primary btn-sm" onClick={save} disabled={!dirty || saving}>
                    {saving ? <Spinner /> : <Save size={14} />} {dirty ? "Save changes" : "Saved"}
                  </button>
                </div>
              </div>
              <Field label="Title">
                <input dir="auto" className="input" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} />
              </Field>
              <div className="mt-4">
                <Field label="Draft content (editable)" hint="Check every name, date and amount. Replace all [placeholders] before use.">
                  <textarea dir="auto" rows={26} className="input font-mono text-[13px] leading-relaxed"
                    value={content} onChange={(e) => setContent(e.target.value)} maxLength={60000} />
                </Field>
              </div>
            </>
          )}
        </section>
      </div>

      <Confirm open={del !== null} onClose={() => setDel(null)} title="Delete draft?" danger confirmLabel="Delete"
        text={`This permanently deletes “${del?.title ?? ""}”.`}
        onConfirm={async () => {
          if (!del) return;
          await api.del(`/api/drafts/${del.id}`);
          if (active?.id === del.id) setActive(null);
          setDel(null);
          await drafts.reload();
          toast("success", "Draft deleted.");
        }} />
    </>
  );
}
