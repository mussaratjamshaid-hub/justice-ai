import { Eye, Lock, Search, UserCheck } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ComplaintBody } from "@/components/ComplaintView";
import { DemoDataBadge, EmptyState, ErrorBox, Field, LoadingBlock, Modal, Notice, PageHeader, Spinner, StatusBadge, useToast } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { CATEGORY_LABEL, fmtDate, STATUS } from "@/lib/format";
import type { Complaint } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export default function AdminComplaints() {
  const [sp] = useSearchParams();
  const toast = useToast();
  const [status, setStatus] = useState("");
  const [unassigned, setUnassigned] = useState(sp.get("unassigned") === "1");
  const [q, setQ] = useState("");
  const { data, error, loading, reload } = useAsync(() => api.get<Complaint[]>(`/api/admin/complaints${qs({ status_: status, unassigned: unassigned || undefined, q })}`), [status, unassigned, q]);
  const officers = useAsync(() => api.get<{ id: number; full_name: string; open_cases: number; is_active: boolean }[]>("/api/admin/officers"));
  const [assign, setAssign] = useState<Complaint | null>(null);
  const [officer, setOfficer] = useState("");
  const [statusFor, setStatusFor] = useState<Complaint | null>(null);
  const [to, setTo] = useState("");
  const [note, setNote] = useState("");
  const [sens, setSens] = useState<Complaint | null>(null);
  const [reason, setReason] = useState("");
  const [revealed, setRevealed] = useState<Complaint | null>(null);
  const [busy, setBusy] = useState(false);
  const go = async (fn: () => Promise<void>) => { setBusy(true); try { await fn(); } catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); } };

  return (
    <>
      <PageHeader eyebrow="Administration" title="Complaint management" subtitle="Assign complaints to officers and manage status. You see metadata only — reading a complaint's private details requires a justified, audited request." />
      <div className="mb-4 flex flex-col gap-2 lg:flex-row">
        <div className="relative flex-1"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-mist-500" /><input className="input pl-9" placeholder="Reference or title…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <select className="input lg:w-52" value={status} onChange={(e) => setStatus(e.target.value)}><option value="">All statuses</option>{Object.entries(STATUS).slice(1, 8).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}</select>
        <label className="chip cursor-pointer gap-2 px-4"><input type="checkbox" className="accent-teal-500" checked={unassigned} onChange={(e) => setUnassigned(e.target.checked)} /> Unassigned only</label>
      </div>
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock /> : !data?.length ? <EmptyState icon={<UserCheck />} title="No complaints match" /> : (
        <div className="card overflow-x-auto"><table className="table">
          <thead><tr><th>Reference</th><th>Title</th><th>Category</th><th>Submitted</th><th>Status</th><th>Officer</th><th>Actions</th></tr></thead>
          <tbody>{data.map((c) => (
            <tr key={c.id}>
              <td className="font-mono text-xs text-teal-300">{c.reference_no}</td>
              <td className="max-w-[240px]"><div className="truncate text-white">{c.title}</div>{c.is_demo && <DemoDataBadge />}</td>
              <td>{CATEGORY_LABEL[c.category ?? ""] ?? "—"}</td><td className="whitespace-nowrap text-xs">{fmtDate(c.submitted_at)}</td><td><StatusBadge status={c.status} /></td>
              <td className="text-xs">{c.assigned_officer?.full_name ?? <span className="text-orange-300">Unassigned</span>}</td>
              <td><div className="flex flex-wrap gap-1.5">
                <button className="btn-ghost btn-sm" onClick={() => { setAssign(c); setOfficer(""); }}><UserCheck size={12} /> {c.assigned_officer ? "Reassign" : "Assign"}</button>
                {!!c.allowed_transitions?.length && <button className="btn-ghost btn-sm" onClick={() => { setStatusFor(c); setTo(""); setNote(""); }}>Status</button>}
                <button className="btn-ghost btn-sm" title="Audited sensitive access" onClick={() => { setSens(c); setReason(""); }}><Lock size={12} /></button>
              </div></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <Modal open={!!assign} onClose={() => setAssign(null)} title={`Assign ${assign?.reference_no}`}
        footer={<><button className="btn-ghost" onClick={() => setAssign(null)}>Cancel</button><button className="btn-primary" disabled={!officer || busy} onClick={() => go(async () => { await api.post(`/api/admin/complaints/${assign!.id}/assign`, { officer_id: Number(officer) }); toast("success", "Officer assigned and notified"); setAssign(null); reload(); officers.reload(); })}>{busy && <Spinner />} Assign</button></>}>
        <Field label="Complaint officer"><select className="input" value={officer} onChange={(e) => setOfficer(e.target.value)}><option value="">Choose…</option>
          {officers.data?.filter((o) => o.is_active).map((o) => <option key={o.id} value={o.id}>{o.full_name} · {o.open_cases} open</option>)}</select></Field>
        <p className="mt-2 text-xs text-mist-500">Reassigning revokes the previous officer's access immediately.</p>
      </Modal>
      <Modal open={!!statusFor} onClose={() => setStatusFor(null)} title={`Update status · ${statusFor?.reference_no}`}
        footer={<><button className="btn-ghost" onClick={() => setStatusFor(null)}>Cancel</button><button className="btn-primary" disabled={!to || busy} onClick={() => go(async () => { await api.post(`/api/admin/complaints/${statusFor!.id}/status`, { status: to, note: note || null }); toast("success", "Status updated"); setStatusFor(null); reload(); })}>{busy && <Spinner />} Update</button></>}>
        <div className="space-y-4">
          <Field label="New status"><select className="input" value={to} onChange={(e) => setTo(e.target.value)}><option value="">Choose…</option>{statusFor?.allowed_transitions?.map((s) => <option key={s} value={s}>{STATUS[s].label}</option>)}</select></Field>
          <Field label="Note to complainant"><textarea className="input" value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        </div>
      </Modal>
      <Modal open={!!sens} onClose={() => setSens(null)} title="Sensitive access request"
        footer={<><button className="btn-ghost" onClick={() => setSens(null)}>Cancel</button><button className="btn-danger" disabled={reason.trim().length < 15 || busy} onClick={() => go(async () => { setRevealed(await api.post<Complaint>(`/api/admin/complaints/${sens!.id}/sensitive-access`, { reason })); setSens(null); })}>{busy && <Spinner />} <Eye size={14} /> Access details</button></>}>
        <Notice tone="warn">Administrators do not have routine access to private complaint details. This access will be recorded in the audit log with your reason, and the complainant will be notified.</Notice>
        <div className="mt-4"><Field label="Reason (min. 15 characters)"><textarea className="input min-h-[90px]" value={reason} onChange={(e) => setReason(e.target.value)} /></Field></div>
      </Modal>
      <Modal open={!!revealed} onClose={() => setRevealed(null)} wide title={`${revealed?.reference_no} · audited view`}>{revealed && <ComplaintBody c={revealed} />}</Modal>
    </>
  );
}
