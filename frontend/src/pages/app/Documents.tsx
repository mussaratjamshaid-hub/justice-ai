import clsx from "clsx";
import { Eye, FileImage, FileStack, FileText, FileUp, Search, Sparkles, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useAiConsent } from "@/components/Consent";
import { DocumentViewer } from "@/components/DocumentViewer";
import { Confirm, EmptyState, ErrorBox, LoadingBlock, ModeBadge, PageHeader, Spinner, StatCard, useToast } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { bytes, fmtDate } from "@/lib/format";
import type { CaseRecord, Doc } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

const CATS = ["general", "contract", "receipt", "correspondence", "identity", "court", "property", "employment", "screenshot", "medical", "financial", "other"];

export default function Documents() {
  const [sp] = useSearchParams();
  const toast = useToast();
  const ensure = useAiConsent();
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [cat, setCat] = useState("");
  const [viewer, setViewer] = useState<number | null>(sp.get("open") ? Number(sp.get("open")) : null);
  const [del, setDel] = useState<Doc | null>(null);
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const [uploadCat, setUploadCat] = useState("general");
  const [uploadCase, setUploadCase] = useState("");
  const ref = useRef<HTMLInputElement>(null);
  const { data, error, loading, reload } = useAsync(() => api.get<Doc[]>(`/api/documents${qs({ q: query, category: cat })}`), [query, cat]);
  const cases = useAsync(() => api.get<CaseRecord[]>("/api/cases"));
  useEffect(() => { const t = setTimeout(() => setQuery(q), 350); return () => clearTimeout(t); }, [q]);
  // Poll while any document analysis is running in the background.
  const analyzing = (data ?? []).some((d) => d.analysis_status === "pending" || d.analysis_status === "processing");
  useEffect(() => {
    if (!analyzing) return;
    const id = setInterval(reload, 4000);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [analyzing]);

  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    const analyze = await ensure();
    setBusy(true);
    for (const f of Array.from(files)) {
      const fd = new FormData(); fd.append("file", f); fd.append("category", uploadCat); fd.append("analyze", String(analyze)); fd.append("analyze_in_background", String(analyze));
      if (uploadCase) fd.append("case_id", uploadCase);
      try { const d = await api.upload<Doc>("/api/documents", fd); toast("success", `Uploaded ${d.original_filename}${d.ocr_used ? " (OCR applied)" : ""}`); d.warnings?.forEach((w) => toast("info", w)); }
      catch (e) { toast("error", `${f.name}: ${(e as Error).message}`); }
    }
    setBusy(false); reload();
  };
  const total = data?.reduce((s, d) => s + d.size_bytes, 0) ?? 0;
  const icon = (m: string) => (m.startsWith("image/") ? <FileImage size={18} /> : <FileText size={18} />);

  return (
    <>
      <PageHeader eyebrow="Document intelligence" title="Documents" subtitle="Securely store and analyse your documents. Text is extracted (with OCR for scans) and summarised. AI output is never treated as verified evidence." />
      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <StatCard label="Documents" value={data?.length ?? "—"} icon={<FileStack size={18} />} />
        <StatCard label="Analysed by AI" value={data?.filter((d) => d.analysis).length ?? "—"} icon={<Sparkles size={18} />} tone="gold" />
        <StatCard label="Storage used" value={bytes(total)} icon={<FileUp size={18} />} tone="sky" />
      </div>

      <div onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={(e) => { e.preventDefault(); setDrag(false); upload(e.dataTransfer.files); }}
        className={clsx("card mb-6 flex flex-col items-center gap-4 border-2 border-dashed p-6 transition md:flex-row", drag ? "border-teal-400/60 bg-teal-400/[0.05]" : "border-white/10")}>
        <div className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-teal-500/15 text-teal-300">{busy ? <Spinner size={22} /> : <FileUp />}</div>
        <div className="flex-1 text-center md:text-left"><div className="font-medium text-white">Drop files here or browse</div><div className="text-xs text-mist-500">PDF, DOCX, TXT, JPG, PNG · max 15 MB · content is validated and stored privately</div></div>
        <select className="input md:w-40" value={uploadCat} onChange={(e) => setUploadCat(e.target.value)}>{CATS.map((c) => <option key={c} value={c}>{c}</option>)}</select>
        <select className="input md:w-52" value={uploadCase} onChange={(e) => setUploadCase(e.target.value)}><option value="">No case</option>{cases.data?.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}</select>
        <button className="btn-primary" onClick={() => ref.current?.click()} disabled={busy}>Browse files</button>
        <input ref={ref} type="file" multiple hidden accept=".pdf,.docx,.txt,.jpg,.jpeg,.png" onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
      </div>

      <div className="mb-4 flex flex-col gap-2 md:flex-row">
        <div className="relative flex-1"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-mist-500" />
          <input className="input pl-9" placeholder="Search file names and document contents…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <select className="input md:w-48" value={cat} onChange={(e) => setCat(e.target.value)}><option value="">All categories</option>{CATS.map((c) => <option key={c} value={c}>{c}</option>)}</select>
      </div>
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock /> : !data?.length ? <EmptyState icon={<FileStack />} title={query ? "No documents match your search" : "No documents yet"} text="Upload contracts, receipts, notices or screenshots to organise and analyse them." /> : (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {data.map((d) => (
            <div key={d.id} className="card card-hover flex flex-col p-4">
              <div className="flex items-start gap-3">
                <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-white/[0.04] text-teal-300 ring-1 ring-white/10">{icon(d.mime_type)}</div>
                <div className="min-w-0 flex-1">
                  <div className="truncate font-medium text-white" title={d.original_filename}>{d.original_filename}</div>
                  <div className="text-xs text-mist-500">{bytes(d.size_bytes)} · {fmtDate(d.uploaded_at)} · {d.category}</div>
                </div>
              </div>
              {d.match_snippet && <p className="mt-3 rounded-lg bg-gold-500/[0.07] p-2 text-xs text-gold-100">{d.match_snippet}</p>}
              {d.analysis?.summary && !d.match_snippet && <p className="mt-3 line-clamp-2 text-xs text-mist-400">{d.analysis.summary}</p>}
              <div className="mt-auto flex items-center justify-between gap-2 pt-4">
                <div className="flex flex-wrap gap-1.5">{d.ocr_used && <span className="chip !py-0.5">OCR</span>}{d.analysis ? <ModeBadge mode={d.analysis_mode} />
                    : d.analysis_status === "pending" || d.analysis_status === "processing"
                      ? <span className="flex items-center gap-1 text-[11px] text-teal-300"><Spinner size={11} /> Analysing in background…</span>
                      : d.analysis_status === "failed"
                        ? <span className="text-[11px] text-rose-300">Analysis failed — open to retry</span>
                        : <span className="text-[11px] text-mist-500">Not analysed</span>}</div>
                <div className="flex gap-1">
                  <button className="btn-ghost btn-sm" onClick={() => setViewer(d.id)}><Eye size={13} /> Open</button>
                  <button className="rounded-lg p-1.5 text-mist-500 hover:bg-white/5 hover:text-rose-300" onClick={() => setDel(d)} aria-label="Delete"><Trash2 size={14} /></button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
      <DocumentViewer docId={viewer} onClose={() => setViewer(null)} onChanged={reload} />
      <Confirm open={!!del} onClose={() => setDel(null)} title="Delete document?" danger confirmLabel="Delete permanently"
        text={<>“{del?.original_filename}” and its extracted text will be permanently deleted from storage.</>} onConfirm={async () => { await api.del(`/api/documents/${del!.id}`); toast("success", "Document deleted"); reload(); }} />
    </>
  );
}
