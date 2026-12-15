import { ArrowLeft, Download, Gavel } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ComplaintBody, ComplaintHeaderMeta } from "@/components/ComplaintView";
import { Card, ErrorBox, Field, LoadingBlock, Notice, PageHeader, SectionTitle, Spinner, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { STATUS } from "@/lib/format";
import type { Complaint } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

const TRANSITIONS: Record<string, string[]> = {
  submitted: ["under_review"], under_review: ["additional_info_required", "referred", "resolved"], additional_info_required: ["under_review", "closed"],
  referred: ["resolved", "closed"], resolved: ["closed"],
};

export default function OfficerComplaint() {
  const { id } = useParams();
  const toast = useToast();
  const { data: c, error, loading, reload } = useAsync(() => api.get<Complaint>(`/api/complaints/${id}`), [id]);
  const [to, setTo] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  if (loading && !c) return <LoadingBlock rows={5} />;
  if (error || !c) return <ErrorBox message={error ?? "Not found"} onRetry={reload} />;
  const allowed = TRANSITIONS[c.status] ?? [];
  const apply = async () => {
    setBusy(true);
    try { await api.post(`/api/officer/complaints/${c.id}/status`, { status: to, note: note || null }); toast("success", `Status updated to ${STATUS[to].label}. The complainant has been notified.`); setTo(""); setNote(""); reload(); }
    catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  return (
    <>
      <Link to="/app/officer" className="mb-4 inline-flex items-center gap-1.5 text-sm text-mist-400 hover:text-white"><ArrowLeft size={15} /> Queue</Link>
      <PageHeader eyebrow={<ComplaintHeaderMeta c={c} />} title={c.title} subtitle={`Complainant: ${c.owner?.full_name} · preferred language: ${c.preferred_language === "ur" ? "Urdu" : "English"}`}
        actions={<button className="btn-ghost" onClick={() => api.download(`/api/complaints/${c.id}/summary.pdf`, `${c.reference_no}.pdf`).catch((e) => toast("error", e.message))}><Download size={15} /> Summary PDF</button>} />
      <Card className="mb-6">
        <SectionTitle icon={<Gavel size={16} />}>Review action</SectionTitle>
        {allowed.length === 0 ? <Notice tone="info">No further status changes are possible for a {STATUS[c.status]?.label.toLowerCase()} complaint.</Notice> : (
          <div className="grid gap-4 lg:grid-cols-[260px_1fr_auto] lg:items-end">
            <Field label="Move to"><select className="input" value={to} onChange={(e) => setTo(e.target.value)}><option value="">Choose status…</option>{allowed.map((s) => <option key={s} value={s}>{STATUS[s].label}</option>)}</select></Field>
            <Field label={to === "additional_info_required" ? "What information is needed? (required)" : "Note to complainant (optional)"}><input className="input" value={note} onChange={(e) => setNote(e.target.value)} placeholder={to === "referred" ? "e.g. Guided to the official NCCIA portal" : ""} /></Field>
            <button className="btn-primary" disabled={!to || busy || (to === "additional_info_required" && note.trim().length < 3)} onClick={apply}>{busy && <Spinner />} Update status</button>
          </div>
        )}
        <p className="mt-3 text-xs text-mist-500">“Referred” means you guided the complainant to an appropriate official body. JUSTICE AI does not file complaints with government departments.</p>
      </Card>
      <ComplaintBody c={c} />
    </>
  );
}
