import { AlertCircle, CheckCircle2, Inbox, ListChecks } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { BarsChart } from "@/components/Charts";
import { Card, DemoDataBadge, EmptyState, ErrorBox, LoadingBlock, PageHeader, SectionTitle, StatCard, StatusBadge } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { CATEGORY_LABEL, fmtDate, STATUS } from "@/lib/format";
import type { Complaint } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export default function OfficerQueue() {
  const [status, setStatus] = useState("");
  const stats = useAsync(() => api.get<{ total: number; by_status: Record<string, number>; by_category: Record<string, number>; awaiting_action: number }>("/api/officer/stats"));
  const { data, error, loading, reload } = useAsync(() => api.get<Complaint[]>(`/api/officer/complaints${qs({ status_: status })}`), [status]);
  const s = stats.data;
  return (
    <>
      <PageHeader eyebrow="Complaint officer" title="My review queue" subtitle="You can only see complaints assigned to you. Every view of complaint details is recorded in the audit log." />
      {s && <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Assigned to me" value={s.total} icon={<Inbox size={18} />} />
        <StatCard label="Awaiting action" value={s.awaiting_action} icon={<AlertCircle size={18} />} tone="gold" />
        <StatCard label="Waiting on complainant" value={s.by_status.additional_info_required ?? 0} icon={<ListChecks size={18} />} tone="violet" />
        <StatCard label="Resolved / closed" value={(s.by_status.resolved ?? 0) + (s.by_status.closed ?? 0)} icon={<CheckCircle2 size={18} />} tone="sky" />
      </div>}
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <div className="mb-4 flex flex-wrap gap-1.5">
            {["", "submitted", "under_review", "additional_info_required", "referred", "resolved", "closed", "withdrawn"].map((k) => (
              <button key={k} onClick={() => setStatus(k)} className={`chip transition ${status === k ? "border-teal-400/50 bg-teal-400/10 text-teal-100" : ""}`}>{k ? STATUS[k].label : "All"}</button>
            ))}
          </div>
          {error && <ErrorBox message={error} onRetry={reload} />}
          {loading && !data ? <LoadingBlock /> : !data?.length ? <EmptyState icon={<Inbox />} title="Nothing in your queue" text="An administrator assigns complaints to officers." /> : (
            <div className="card overflow-x-auto"><table className="table">
              <thead><tr><th>Reference</th><th>Complaint</th><th>Category</th><th>Submitted</th><th>Status</th></tr></thead>
              <tbody>{data.map((c) => (
                <tr key={c.id}>
                  <td><Link to={`/app/officer/complaints/${c.id}`} className="font-mono text-xs text-teal-300 hover:underline">{c.reference_no}</Link></td>
                  <td className="max-w-xs"><Link to={`/app/officer/complaints/${c.id}`} className="block truncate text-white hover:underline">{c.title}</Link>{c.is_demo && <DemoDataBadge />}</td>
                  <td>{CATEGORY_LABEL[c.category ?? ""] ?? "—"}</td><td className="whitespace-nowrap text-xs">{fmtDate(c.submitted_at)}</td><td><StatusBadge status={c.status} /></td>
                </tr>
              ))}</tbody>
            </table></div>
          )}
        </div>
        <Card><SectionTitle>My caseload by category</SectionTitle>
          {s && Object.keys(s.by_category).length ? <BarsChart data={Object.entries(s.by_category).map(([k, v]) => ({ category: CATEGORY_LABEL[k] ?? k, count: v }))} xKey="category" yKey="count" horizontal height={260} /> : <p className="text-sm text-mist-500">No data yet.</p>}
        </Card>
      </div>
    </>
  );
}
