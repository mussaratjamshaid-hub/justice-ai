import { ChevronLeft, ChevronRight, Lock, Search } from "lucide-react";
import { useState } from "react";
import { ErrorBox, LoadingBlock, PageHeader } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { useAsync } from "@/lib/useAsync";

interface Log { id: number; actor: { full_name: string; role: string } | null; action: string; entity_type: string | null; entity_id: string | null; sensitive: boolean; ip: string | null; details: Record<string, unknown> | null; created_at: string }

export default function AdminAudit() {
  const [action, setAction] = useState("");
  const [sensitive, setSensitive] = useState(false);
  const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useAsync(() => api.get<{ total: number; items: Log[] }>(`/api/admin/audit-logs${qs({ action, sensitive: sensitive || undefined, page, page_size: 50 })}`), [action, sensitive, page]);
  const pages = data ? Math.max(1, Math.ceil(data.total / 50)) : 1;
  return (
    <>
      <PageHeader eyebrow="Administration" title="Audit logs" subtitle="Immutable record of security-relevant actions, including every access to shared or sensitive information." />
      <div className="mb-4 flex flex-col gap-2 md:flex-row">
        <div className="relative flex-1"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-mist-500" /><input className="input pl-9" placeholder="Filter by action, e.g. complaint, document, auth.login" value={action} onChange={(e) => { setAction(e.target.value); setPage(1); }} /></div>
        <label className="chip cursor-pointer gap-2 px-4"><input type="checkbox" className="accent-teal-500" checked={sensitive} onChange={(e) => { setSensitive(e.target.checked); setPage(1); }} /> <Lock size={12} /> Sensitive only</label>
      </div>
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock rows={6} /> : (
        <>
          <div className="card overflow-x-auto"><table className="table">
            <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Entity</th><th>IP</th><th>Details</th></tr></thead>
            <tbody>{data?.items.map((l) => (
              <tr key={l.id}>
                <td className="whitespace-nowrap text-xs">{fmtDate(l.created_at, true)}</td>
                <td className="text-xs"><div className="text-white">{l.actor?.full_name ?? "System"}</div><div className="text-mist-500">{l.actor?.role}</div></td>
                <td><span className="font-mono text-xs text-teal-200">{l.action}</span>{l.sensitive && <span className="badge ml-2 border-orange-400/40 bg-orange-500/10 text-orange-200"><Lock size={10} /> sensitive</span>}</td>
                <td className="text-xs">{l.entity_type ? `${l.entity_type} #${l.entity_id}` : "—"}</td>
                <td className="font-mono text-xs">{l.ip ?? "—"}</td>
                <td className="max-w-xs truncate font-mono text-[11px] text-mist-500" title={l.details ? JSON.stringify(l.details) : ""}>{l.details ? JSON.stringify(l.details) : ""}</td>
              </tr>
            ))}</tbody>
          </table></div>
          <div className="mt-4 flex items-center justify-between text-sm text-mist-400">
            <span>{data?.total ?? 0} entries</span>
            <div className="flex items-center gap-2"><button className="btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft size={14} /></button>Page {page} / {pages}<button className="btn-ghost btn-sm" disabled={page >= pages} onClick={() => setPage(page + 1)}><ChevronRight size={14} /></button></div>
          </div>
        </>
      )}
    </>
  );
}
