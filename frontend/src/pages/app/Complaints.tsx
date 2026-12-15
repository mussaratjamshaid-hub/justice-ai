import { Inbox, Plus, Search } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Card, DemoDataBadge, EmptyState, ErrorBox, LoadingBlock, PageHeader, StatusBadge } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { CATEGORY_LABEL, fmtDate, STATUS } from "@/lib/format";
import type { Complaint } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export default function Complaints() {
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const { data, error, loading, reload } = useAsync(() => api.get<Complaint[]>(`/api/complaints${qs({ status_: status, category, q: query })}`), [status, category, query]);
  const cats = useAsync(() => api.get<{ slug: string; name_en: string }[]>("/api/complaints/categories"));
  return (
    <>
      <PageHeader eyebrow="Complaint portal" title="My complaints" subtitle="Complaints registered in JUSTICE AI are reviewed by complaint officers. They are not automatically filed with any government department."
        actions={<Link to="/app/complaints/new" className="btn-primary"><Plus size={16} /> New complaint</Link>} />
      <Card className="mb-5 !p-3">
        <div className="flex flex-col gap-2 md:flex-row">
          <form className="relative flex-1" onSubmit={(e) => { e.preventDefault(); setQuery(q); }}>
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-mist-500" />
            <input className="input pl-9" placeholder="Search by title or reference…" value={q} onChange={(e) => setQ(e.target.value)} onBlur={() => setQuery(q)} />
          </form>
          <select className="input md:w-52" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {Object.entries(STATUS).slice(0, 8).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
          <select className="input md:w-52" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All categories</option>
            {cats.data?.map((c) => <option key={c.slug} value={c.slug}>{c.name_en}</option>)}
          </select>
        </div>
      </Card>
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock /> : data && data.length === 0 ? (
        <EmptyState icon={<Inbox />} title={query || status || category ? "No matching complaints" : "No complaints yet"}
          text="Register a complaint to receive a reference number, an AI summary and recommended next steps." action={<Link to="/app/complaints/new" className="btn-primary"><Plus size={16} /> Register a complaint</Link>} />
      ) : data && (
        <div className="grid gap-3">
          {data.map((c) => (
            <Link key={c.id} to={c.status === "draft" ? `/app/complaints/${c.id}/edit` : `/app/complaints/${c.id}`} className="card card-hover flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-teal-300">{c.reference_no}</span>
                  {c.is_demo && <DemoDataBadge />}
                  {c.status === "additional_info_required" && <span className="badge border-orange-400/40 bg-orange-500/10 text-orange-200">Action needed</span>}
                </div>
                <div className="mt-1 truncate font-medium text-white">{c.title}</div>
                <div className="mt-1 text-xs text-mist-500">{CATEGORY_LABEL[c.category ?? ""] ?? "Uncategorised"} · {c.submitted_at ? `Submitted ${fmtDate(c.submitted_at)}` : `Created ${fmtDate(c.created_at)}`}{c.assigned_officer ? ` · Officer: ${c.assigned_officer.full_name}` : ""}</div>
              </div>
              <StatusBadge status={c.status} />
            </Link>
          ))}
        </div>
      )}
    </>
  );
}
