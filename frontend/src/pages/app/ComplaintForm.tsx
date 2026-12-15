import clsx from "clsx";
import { Check, ChevronLeft, ChevronRight, FileUp, Save, Send, ShieldCheck, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Card, ErrorBox, Field, Notice, PageHeader, Spinner, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { bytes } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Complaint, Doc } from "@/lib/types";

const STEPS = ["Details", "What happened", "Evidence", "Review & consent"];
type Form = { title: string; category: string; description: string; incident_date: string; location: string; involved_party: string; preferred_language: "en" | "ur"; consent_given: boolean };

export default function ComplaintForm() {
  const { id } = useParams();
  const nav = useNavigate();
  const toast = useToast();
  const { user } = useAuth();
  const { lang } = useI18n();
  const [step, setStep] = useState(0);
  const [cid, setCid] = useState<number | null>(id ? Number(id) : null);
  const [cats, setCats] = useState<{ slug: string; name_en: string; name_ur: string }[]>([]);
  const [f, setF] = useState<Form>({ title: "", category: "", description: "", incident_date: "", location: "", involved_party: "", preferred_language: lang, consent_given: false });
  const [docs, setDocs] = useState<Doc[]>([]);
  const [status, setStatus] = useState("draft");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { api.get<typeof cats>("/api/complaints/categories").then(setCats); }, []);
  useEffect(() => {
    if (!id) return;
    api.get<Complaint>(`/api/complaints/${id}`).then((c) => {
      if (!["draft", "additional_info_required"].includes(c.status)) { nav(`/app/complaints/${id}`, { replace: true }); return; }
      setF({ title: c.title, category: c.category ?? "", description: c.description ?? "", incident_date: c.incident_date ?? "", location: c.location ?? "",
        involved_party: c.involved_party ?? "", preferred_language: (c.preferred_language as "en" | "ur") ?? "en", consent_given: !!c.consent_given });
      setDocs(c.documents ?? []);
      setStatus(c.status);
    }).catch((e) => setErr(e.message));
  }, [id, nav]);

  const payload = () => ({ ...f, category: f.category || null, incident_date: f.incident_date || null, location: f.location || null, involved_party: f.involved_party || null });

  const save = async (silent = false): Promise<number | null> => {
    if (f.title.trim().length < 5) { setErr("Please give the complaint a title of at least 5 characters."); setStep(0); return null; }
    setErr(null);
    try {
      const c = cid ? await api.patch<Complaint>(`/api/complaints/${cid}`, payload()) : await api.post<Complaint>("/api/complaints", payload());
      if (!cid) { setCid(c.id); window.history.replaceState(null, "", `/app/complaints/${c.id}/edit`); }
      if (!silent) toast("success", `Draft saved · ${c.reference_no}`);
      return c.id;
    } catch (e) { setErr((e as Error).message); return null; }
  };

  const next = async () => {
    if (step === 0 && f.title.trim().length < 5) return setErr("Title must be at least 5 characters.");
    if (step === 1 && f.description.trim().length < 30) return setErr("Please describe the incident in at least 30 characters.");
    setBusy("next");
    const ok = await save(true);
    setBusy(null);
    if (ok) setStep((s) => Math.min(s + 1, 3));
  };

  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    const id_ = cid ?? (await save(true));
    if (!id_) return;
    setBusy("upload");
    for (const file of Array.from(files)) {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("complaint_id", String(id_));
      fd.append("category", "general");
      try { const d = await api.upload<Doc>("/api/documents", fd); setDocs((x) => [...x, d]); toast("success", `Uploaded ${d.original_filename}`); }
      catch (e) { toast("error", `${file.name}: ${(e as Error).message}`); }
    }
    setBusy(null);
  };

  const submit = async () => {
    if (!f.consent_given) return setErr("Please confirm the consent and privacy statement.");
    setBusy("submit");
    const id_ = await save(true);
    if (!id_) return setBusy(null);
    try {
      const c = await api.post<Complaint>(`/api/complaints/${id_}/submit`);
      toast("success", `Complaint submitted · ${c.reference_no}`);
      nav(`/app/complaints/${c.id}`);
    } catch (e) { setErr((e as Error).message); } finally { setBusy(null); }
  };

  const set = <K extends keyof Form>(k: K, v: Form[K]) => setF((x) => ({ ...x, [k]: v }));
  const catName = cats.find((c) => c.slug === f.category)?.name_en;

  return (
    <>
      <PageHeader eyebrow="Complaint registration" title={cid ? "Complete your complaint" : "Register a complaint"}
        subtitle="Your complaint is recorded inside JUSTICE AI for review and guidance. It is not filed with any government office — we'll point you to the right official channel." />
      <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
        <Card className="h-fit !p-4">
          <ol className="space-y-1">
            {STEPS.map((s, i) => (
              <li key={s}>
                <button onClick={() => (i <= step || cid) && setStep(i)} className={clsx("flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm transition", i === step ? "bg-white/[0.06] text-white" : "text-mist-400 hover:text-mist-200")}>
                  <span className={clsx("grid h-6 w-6 place-items-center rounded-full text-[11px] font-bold", i < step ? "bg-teal-500 text-ink-950" : i === step ? "bg-gold-500 text-ink-950" : "bg-white/10")}>{i < step ? <Check size={12} /> : i + 1}</span>{s}
                </button>
              </li>
            ))}
          </ol>
        </Card>

        <Card>
          {err && <div className="mb-5"><ErrorBox message={err} /></div>}
          {user && !user.email_verified && step === 3 && <Notice tone="gold" className="mb-5">You'll need to verify your email address before submitting. You can save this draft now.</Notice>}

          {step === 0 && (
            <div className="grid gap-5 sm:grid-cols-2">
              <div className="sm:col-span-2"><Field label="Complaint title" hint="A short, factual title, e.g. “Salary withheld since August 2026”."><input className="input" maxLength={200} value={f.title} onChange={(e) => set("title", e.target.value)} /></Field></div>
              <Field label="Category" hint="Not sure? Leave it — AI will suggest one on submission.">
                <select className="input" value={f.category} onChange={(e) => set("category", e.target.value)}>
                  <option value="">Let AI suggest</option>
                  {cats.map((c) => <option key={c.slug} value={c.slug}>{c.name_en} · {c.name_ur}</option>)}
                </select>
              </Field>
              <Field label="Incident date"><input className="input" type="date" max={new Date().toISOString().slice(0, 10)} value={f.incident_date} onChange={(e) => set("incident_date", e.target.value)} /></Field>
              <Field label="Relevant location"><input className="input" placeholder="City / district / address" value={f.location} onChange={(e) => set("location", e.target.value)} /></Field>
              <Field label="Involved organisation or party"><input className="input" placeholder="e.g. employer, shop, landlord" value={f.involved_party} onChange={(e) => set("involved_party", e.target.value)} /></Field>
              <Field label="Preferred language">
                <select className="input" value={f.preferred_language} onChange={(e) => set("preferred_language", e.target.value as "en" | "ur")}><option value="en">English</option><option value="ur">اردو (Urdu)</option></select>
              </Field>
            </div>
          )}

          {step === 1 && (
            <Field label="Detailed incident description" hint={`${f.description.length}/20000 · Include what happened, when, who was involved and what you have already tried.`}>
              <textarea dir="auto" className="input min-h-[280px] leading-relaxed" value={f.description} onChange={(e) => set("description", e.target.value)}
                placeholder="On 1 August 2026 my employer stopped paying my salary. I emailed HR on 5 October 2026…" />
            </Field>
          )}

          {step === 2 && (
            <div>
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-white/10 bg-ink-950/40 px-6 py-12 text-center transition hover:border-teal-400/40"
                onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); upload(e.dataTransfer.files); }}>
                {busy === "upload" ? <Spinner size={28} className="text-teal-300" /> : <FileUp size={30} className="text-teal-300" />}
                <span className="mt-3 font-medium text-white">Drop files or click to upload supporting documents & evidence</span>
                <span className="mt-1 text-xs text-mist-500">PDF, DOCX, TXT, JPG, PNG · up to 15 MB each · stored privately</span>
                <input type="file" multiple className="hidden" accept=".pdf,.docx,.txt,.jpg,.jpeg,.png" onChange={(e) => upload(e.target.files)} />
              </label>
              <ul className="mt-4 space-y-2">
                {docs.map((d) => (
                  <li key={d.id} className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-ink-950/40 px-4 py-2.5 text-sm">
                    <span className="truncate text-mist-100">{d.original_filename}</span><span className="text-xs text-mist-500">{bytes(d.size_bytes)}</span>
                  </li>
                ))}
              </ul>
              <p className="mt-4 text-xs text-mist-500">Uploaded files are evidence you provide. JUSTICE AI does not verify their authenticity.</p>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-5">
              <div className="grid gap-4 rounded-xl border border-white/[0.06] bg-ink-950/40 p-5 text-sm sm:grid-cols-2">
                {[["Title", f.title], ["Category", catName ?? "AI will suggest"], ["Incident date", f.incident_date || "—"], ["Location", f.location || "—"], ["Involved party", f.involved_party || "—"], ["Attachments", `${docs.length} file(s)`]].map(([k, v]) => (
                  <div key={k}><div className="label !mb-0.5">{k}</div><div className="text-mist-100">{v}</div></div>
                ))}
                <div className="sm:col-span-2"><div className="label !mb-0.5">Description</div><p dir="auto" className="whitespace-pre-wrap text-mist-200">{f.description || "—"}</p></div>
              </div>
              <label className="flex items-start gap-3 rounded-xl border border-teal-400/20 bg-teal-400/[0.05] p-4 text-sm text-mist-200">
                <input type="checkbox" className="mt-1 accent-teal-500" checked={f.consent_given} onChange={(e) => set("consent_given", e.target.checked)} />
                <span><ShieldCheck size={15} className="mb-0.5 mr-1 inline text-teal-300" /> I confirm the information is true to the best of my knowledge. I consent to JUSTICE AI storing it securely, processing it with AI to generate a summary and next steps, and sharing it with the complaint officer assigned to review it. I understand this is <b>not</b> an official filing with any government department.</span>
              </label>
            </div>
          )}

          <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.06] pt-5">
            <div className="flex gap-2">
              {step > 0 && <button className="btn-ghost" onClick={() => setStep((s) => s - 1)}><ChevronLeft size={16} /> Back</button>}
              <button className="btn-ghost" onClick={() => save()} disabled={!!busy}><Save size={16} /> Save draft</button>
              {cid && <Link to="/app/complaints" className="btn-ghost"><Trash2 size={15} /> Close</Link>}
            </div>
            {step < 3 ? <button className="btn-primary" onClick={next} disabled={!!busy}>{busy === "next" && <Spinner />} Continue <ChevronRight size={16} /></button>
              : status !== "draft" ? <button className="btn-primary" onClick={async () => { if (await save()) nav(`/app/complaints/${cid}`); }} disabled={!!busy}><Save size={16} /> Save changes</button>
              : <button className="btn-gold" onClick={submit} disabled={!!busy || !f.consent_given}>{busy === "submit" ? <Spinner /> : <Send size={16} />} Submit complaint</button>}
          </div>
        </Card>
      </div>
    </>
  );
}
