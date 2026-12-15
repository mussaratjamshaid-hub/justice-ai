import { ArrowLeft, Briefcase, Download, Edit3, FileUp, MessageSquareReply, Undo2 } from "lucide-react";
import { useRef, useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { ComplaintBody, ComplaintHeaderMeta } from "@/components/ComplaintView";
import { ErrorBox, Field, LoadingBlock, Modal, Notice, PageHeader, Spinner, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import type { CaseRecord, Complaint, Doc } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export default function ComplaintDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const toast = useToast();
  const { data: c, error, loading, reload } = useAsync(() => api.get<Complaint>(`/api/complaints/${id}`), [id]);
  const [modal, setModal] = useState<"withdraw" | "respond" | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  if (loading && !c) return <LoadingBlock rows={5} />;
  if (error || !c) return <ErrorBox message={error ?? "Not found"} onRetry={reload} />;
  if (c.status === "draft") return <Navigate to={`/app/complaints/${c.id}/edit`} replace />;

  const act = async (kind: "withdraw" | "respond") => {
    setBusy(kind);
    try { await api.post(`/api/complaints/${c.id}/${kind}`, { note }); toast("success", kind === "withdraw" ? "Complaint withdrawn" : "Response sent to the reviewing officer"); setModal(null); setNote(""); reload(); }
    catch (e) { toast("error", (e as Error).message); } finally { setBusy(null); }
  };
  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    setBusy("upload");
    for (const f of Array.from(files)) {
      const fd = new FormData(); fd.append("file", f); fd.append("complaint_id", String(c.id));
      try { await api.upload<Doc>("/api/documents", fd); toast("success", `Uploaded ${f.name}`); } catch (e) { toast("error", (e as Error).message); }
    }
    setBusy(null); reload();
  };
  const toCase = async () => {
    setBusy("case");
    try {
      const k = await api.post<CaseRecord>("/api/cases", { title: c.title, situation: c.description, category: null, complaint_id: c.id, consent_given: true, generate: false });
      nav(`/app/cases/${k.id}`);
    } catch (e) { toast("error", (e as Error).message); } finally { setBusy(null); }
  };
  const open = !["closed", "withdrawn", "resolved"].includes(c.status);

  return (
    <>
      <Link to="/app/complaints" className="mb-4 inline-flex items-center gap-1.5 text-sm text-mist-400 hover:text-white"><ArrowLeft size={15} /> All complaints</Link>
      <PageHeader eyebrow={<ComplaintHeaderMeta c={c} />} title={c.title}
        actions={<>
          <button className="btn-ghost" disabled={busy === "pdf"} onClick={async () => { setBusy("pdf"); await api.download(`/api/complaints/${c.id}/summary.pdf`, `${c.reference_no}-summary.pdf`).catch((e) => toast("error", e.message)); setBusy(null); }}>
            {busy === "pdf" ? <Spinner /> : <Download size={16} />} Summary PDF</button>
          {open && <button className="btn-ghost" onClick={() => fileRef.current?.click()} disabled={busy === "upload"}>{busy === "upload" ? <Spinner /> : <FileUp size={16} />} Add documents</button>}
          <button className="btn-ghost" onClick={toCase} disabled={busy === "case"}><Briefcase size={16} /> Prepare case</button>
          {open && c.status !== "referred" && <button className="btn-danger" onClick={() => setModal("withdraw")}><Undo2 size={16} /> Withdraw</button>}
        </>} />
      <input ref={fileRef} type="file" multiple hidden accept=".pdf,.docx,.txt,.jpg,.jpeg,.png" onChange={(e) => upload(e.target.files)} />
      <Notice tone="gold" className="mb-6">{c.notice}</Notice>
      {c.status === "additional_info_required" && (
        <Notice tone="warn" className="mb-6">
          <div className="font-semibold">The reviewing officer needs more information.</div>
          <div className="mt-1">{[...(c.history ?? [])].reverse().find((h) => h.to_status === "additional_info_required")?.note}</div>
          <div className="mt-3 flex flex-wrap gap-2">
            <button className="btn-gold btn-sm" onClick={() => setModal("respond")}><MessageSquareReply size={14} /> Respond</button>
            <Link className="btn-ghost btn-sm" to={`/app/complaints/${c.id}/edit`}><Edit3 size={14} /> Edit details</Link>
            <button className="btn-ghost btn-sm" onClick={() => fileRef.current?.click()}><FileUp size={14} /> Upload documents</button>
          </div>
        </Notice>
      )}
      <ComplaintBody c={c} />
      <Modal open={!!modal} onClose={() => setModal(null)} title={modal === "withdraw" ? "Withdraw complaint" : "Respond to the officer"}
        footer={<><button className="btn-ghost" onClick={() => setModal(null)}>Cancel</button>
          <button className={modal === "withdraw" ? "btn-danger" : "btn-primary"} disabled={note.trim().length < 3 || !!busy} onClick={() => act(modal!)}>{busy && <Spinner />}{modal === "withdraw" ? "Withdraw" : "Send response"}</button></>}>
        <Field label={modal === "withdraw" ? "Reason for withdrawal" : "Your response"}><textarea className="input min-h-[120px]" value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      </Modal>
    </>
  );
}
