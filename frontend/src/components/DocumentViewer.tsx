import { AlertTriangle, Download, FileText, ScanText, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { bytes, fmtDate } from "@/lib/format";
import type { Doc } from "@/lib/types";
import { useAiConsent } from "./Consent";
import { List, Modal, ModeBadge, Spinner, Tabs, useToast } from "./ui";

/** Preview + AI analysis of one document. Files are fetched with the auth header and shown via object URLs. */
export function DocumentViewer({ docId, onClose, onChanged, readOnly }: { docId: number | null; onClose: () => void; onChanged?: () => void; readOnly?: boolean }) {
  const [doc, setDoc] = useState<Doc | null>(null);
  const [url, setUrl] = useState<string | null>(null);
  const [tab, setTab] = useState<"analysis" | "preview" | "text">("analysis");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const ensure = useAiConsent();

  useEffect(() => {
    setDoc(null); setUrl(null); setTab("analysis");
    if (!docId) return;
    let objectUrl: string | null = null;
    api.get<Doc>(`/api/documents/${docId}`).then((d) => {
      setDoc(d);
      if (d.mime_type.startsWith("image/") || d.mime_type === "application/pdf" || d.mime_type === "text/plain")
        api.blob(`/api/documents/${docId}/file?inline=true`).then((b) => { objectUrl = URL.createObjectURL(b); setUrl(objectUrl); }).catch(() => {});
    }).catch((e) => toast("error", e.message));
    return () => { if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [docId, toast]);

  const analyze = async () => {
    if (!doc || !(await ensure())) return;
    setBusy(true);
    try { setDoc(await api.post<Doc>(`/api/documents/${doc.id}/analyze`)); onChanged?.(); toast("success", "Analysis complete"); }
    catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  const a = doc?.analysis;

  return (
    <Modal open={docId !== null} onClose={onClose} wide title={doc ? <span className="flex items-center gap-2"><FileText size={18} className="text-teal-300" /> <span className="truncate">{doc.original_filename}</span></span> : "Document"}
      footer={doc && <>
        <span className="mr-auto self-center text-xs text-mist-500">{bytes(doc.size_bytes)} · {doc.page_count ? `${doc.page_count} page(s) · ` : ""}uploaded {fmtDate(doc.uploaded_at)}{doc.ocr_used ? " · OCR" : ""}</span>
        <button className="btn-ghost" onClick={() => api.download(`/api/documents/${doc.id}/file`, doc.original_filename)}><Download size={15} /> Download</button>
        {!readOnly && <button className="btn-primary" onClick={analyze} disabled={busy || !doc.has_text}>{busy ? <Spinner /> : <Sparkles size={15} />} {a ? "Re-analyse" : "Analyse with AI"}</button>}
      </>}>
      {!doc ? <div className="grid place-items-center py-16 text-teal-300"><Spinner size={26} /></div> : (
        <>
          <Tabs value={tab} onChange={setTab} tabs={[{ id: "analysis", label: "AI analysis" }, { id: "preview", label: "Preview" }, { id: "text", label: <><ScanText size={14} /> Extracted text</> }]} />
          {tab === "analysis" && (!a ? (
            <div className="py-10 text-center text-sm text-mist-400">{doc.has_text ? "No analysis yet. Run AI analysis to get a summary, key dates, names and important clauses." : "No readable text was extracted from this file."}</div>
          ) : (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center gap-2">{a.document_type && <span className="badge border-teal-400/30 bg-teal-400/10 text-teal-200">{a.document_type}</span>}<ModeBadge mode={doc.analysis_mode} /></div>
              <div className="flex gap-2 rounded-xl border border-orange-400/25 bg-orange-500/[0.06] p-3 text-xs text-orange-100"><AlertTriangle size={14} className="shrink-0" /> AI-extracted information is not verified evidence. Check every item against the original document.</div>
              {a.summary && <div><div className="label">Summary</div><p className="text-sm leading-relaxed text-mist-200">{a.summary}</p></div>}
              {a.plain_language_explanation && <div><div className="label">In plain language</div><p className="text-sm leading-relaxed text-mist-200">{a.plain_language_explanation}</p></div>}
              <div className="grid gap-5 md:grid-cols-2">
                <div><div className="label">Key dates</div>
                  {a.key_dates?.length ? <ul className="space-y-1.5">{a.key_dates.map((d, i) => <li key={i} className="text-sm"><span className="font-mono text-gold-200">{d.date}</span> <span className="text-mist-400">— {d.description}</span></li>)}</ul> : <p className="text-sm italic text-mist-500">None detected</p>}
                </div>
                <div><div className="label">Names & organisations</div><List items={a.names} empty="None detected" /></div>
              </div>
              <div><div className="label">Important clauses</div>
                {a.important_clauses?.length ? <div className="space-y-2">{a.important_clauses.map((c, i) => (
                  <div key={i} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3"><div className="text-xs font-semibold text-teal-200">{c.title}</div>
                    <p className="mt-1 border-l-2 border-gold-500/40 pl-3 text-sm italic text-mist-200">“{c.text}”</p><p className="mt-1.5 text-xs text-mist-400">{c.explanation}</p></div>
                ))}</div> : <p className="text-sm italic text-mist-500">None detected</p>}
              </div>
              <div className="grid gap-5 md:grid-cols-2">
                <div><div className="label">Potentially missing information</div><List items={a.missing_information} empty="Nothing flagged" /></div>
                <div><div className="label">Cautions</div><List items={a.cautions} /></div>
              </div>
            </div>
          ))}
          {tab === "preview" && (url ? (
            doc.mime_type.startsWith("image/") ? <img src={url} alt={doc.original_filename} className="mx-auto max-h-[60vh] rounded-xl" />
              : <iframe src={url} title="Preview" className="h-[60vh] w-full rounded-xl border border-white/10 bg-white" sandbox="" />
          ) : <div className="py-12 text-center text-sm text-mist-400">Preview is not available for this file type. Download it to view.</div>)}
          {tab === "text" && <pre dir="auto" className="max-h-[60vh] overflow-auto whitespace-pre-wrap rounded-xl border border-white/[0.06] bg-ink-950/60 p-4 text-xs leading-relaxed text-mist-300">{doc.extracted_text || "No text extracted."}</pre>}
        </>
      )}
    </Modal>
  );
}
