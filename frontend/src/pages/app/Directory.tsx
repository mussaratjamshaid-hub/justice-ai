import clsx from "clsx";
import { AlertTriangle, BookOpen, Building2, ExternalLink, Mail, MapPin, Phone, Search, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Card, EmptyState, ErrorBox, LoadingBlock, PageHeader, Tabs, VerifyBadge } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { CATEGORY_LABEL, fmtDate } from "@/lib/format";
import type { Portal } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

interface Source { id: number; title: string; jurisdiction: string; year: number | null; categories: string[]; official_url: string | null; verification_status: string; verified_at: string | null; notes: string | null; scope_note: string | null }

const CATS = ["", "workplace", "consumer", "property", "family", "cybercrime", "harassment", "financial", "other"];

export default function Directory() {
  const [tab, setTab] = useState<"portals" | "laws">("portals");
  const [cat, setCat] = useState("");
  const [q, setQ] = useState("");
  const portals = useAsync(() => api.get<Portal[]>(`/api/directory/portals${qs({ category: cat, q })}`), [cat, q]);
  const laws = useAsync(() => api.get<Source[]>("/api/directory/legal-sources"));
  return (
    <>
      <PageHeader eyebrow="Official channels" title="Complaint portal directory"
        subtitle="Verified public complaint channels in Pakistan. JUSTICE AI does not submit complaints to these bodies on your behalf — follow the official links." />
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "portals", label: <><Building2 size={15} /> Official portals</> }, { id: "laws", label: <><BookOpen size={15} /> Legal knowledge base</> }]} />
      {tab === "portals" && (
        <>
          <div className="mb-5 flex flex-col gap-3 lg:flex-row lg:items-center">
            <div className="relative flex-1"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-mist-500" />
              <input className="input pl-9" placeholder="Search organisations…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
            <div className="flex flex-wrap gap-1.5">
              {CATS.map((c) => (
                <button key={c} onClick={() => setCat(c)} className={clsx("chip transition", cat === c && "border-teal-400/50 bg-teal-400/10 text-teal-100")}>{c ? CATEGORY_LABEL[c] : "All"}</button>
              ))}
            </div>
          </div>
          {portals.error && <ErrorBox message={portals.error} onRetry={portals.reload} />}
          {portals.loading && !portals.data ? <LoadingBlock /> : portals.data?.length === 0 ? <EmptyState icon={<Building2 />} title="No matching portals" /> : (
            <div className="grid gap-4 lg:grid-cols-2">
              {portals.data?.map((p) => (
                <Card key={p.id} hover className="flex flex-col">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="font-display text-lg font-semibold text-white">{p.name}</h3>
                      {p.name_ur && <div className="font-urdu text-sm text-mist-400" dir="rtl">{p.name_ur}</div>}
                    </div>
                    <VerifyBadge status={p.verification_status} />
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    <span className="chip">{p.jurisdiction}</span>
                    {p.categories.map((c) => <span key={c} className="chip">{CATEGORY_LABEL[c] ?? c}</span>)}
                  </div>
                  {p.verification_status === "pending" && <div className="mt-3 flex gap-2 rounded-lg border border-orange-400/30 bg-orange-500/10 p-2.5 text-xs text-orange-100"><AlertTriangle size={14} className="shrink-0" /> Details not yet verified — check the official website before relying on this entry.</div>}
                  <p className="mt-3 text-sm text-mist-300"><span className="font-semibold text-mist-100">Who can complain: </span>{p.eligibility}</p>
                  {p.guidance.length > 0 && (
                    <ul className="mt-3 space-y-1.5">{p.guidance.map((g, i) => <li key={i} className="flex gap-2 text-sm text-mist-300"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-teal-400" />{g}</li>)}</ul>
                  )}
                  <div className="mt-4 grid gap-1.5 text-xs text-mist-400">
                    {p.phone && <span className="flex items-center gap-2"><Phone size={13} className="text-teal-300" /> {p.phone}</span>}
                    {p.email && <span className="flex items-center gap-2"><Mail size={13} className="text-teal-300" /> {p.email}</span>}
                    {p.address && <span className="flex items-center gap-2"><MapPin size={13} className="text-teal-300" /> {p.address}</span>}
                  </div>
                  {p.notes && <p className="mt-3 text-xs italic text-mist-500">{p.notes}</p>}
                  <div className="mt-auto flex flex-wrap items-center justify-between gap-3 pt-5">
                    <span className="text-[11px] text-mist-500" title={p.verification_source ?? ""}>
                      <ShieldCheck size={12} className="mb-0.5 mr-1 inline" />{p.last_verified_at ? `Last verified ${fmtDate(p.last_verified_at)}` : "Not yet verified"}
                    </span>
                    <div className="flex gap-2">
                      <a href={p.website} target="_blank" rel="noreferrer noopener" className="btn-ghost btn-sm">Website <ExternalLink size={12} /></a>
                      {p.complaint_url && <a href={p.complaint_url} target="_blank" rel="noreferrer noopener" className="btn-primary btn-sm">File on official portal <ExternalLink size={12} /></a>}
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </>
      )}
      {tab === "laws" && (
        <>
          <Card className="mb-5 !p-4 text-sm text-mist-300">
            The assistant may only cite passages stored here. <b className="text-teal-200">Official text</b> entries contain text ingested from official publications.
            <b className="text-gold-200"> Metadata verified</b> entries confirm the law's title and publisher but hold an editorial scope note, not statutory text.
            <b className="text-orange-200"> Pending verification</b> entries await administrator review.
          </Card>
          {laws.loading && !laws.data ? <LoadingBlock /> : (
            <div className="card overflow-x-auto">
              <table className="table">
                <thead><tr><th>Law / source</th><th>Jurisdiction</th><th>Topics</th><th>Status</th><th>Checked</th></tr></thead>
                <tbody>
                  {laws.data?.map((s) => (
                    <tr key={s.id}>
                      <td className="max-w-md">
                        <div className="font-medium text-white">{s.title}</div>
                        {s.scope_note && <div className="mt-1 line-clamp-2 text-xs text-mist-400">{s.scope_note}</div>}
                        {s.official_url && <a href={s.official_url} target="_blank" rel="noreferrer noopener" className="mt-1 inline-flex items-center gap-1 text-xs text-teal-300 hover:underline">Official source <ExternalLink size={10} /></a>}
                      </td>
                      <td className="whitespace-nowrap">{s.jurisdiction}</td>
                      <td><div className="flex flex-wrap gap-1">{s.categories.map((c) => <span key={c} className="chip !py-0.5">{CATEGORY_LABEL[c] ?? c}</span>)}</div></td>
                      <td><VerifyBadge status={s.verification_status} /></td>
                      <td className="whitespace-nowrap text-xs">{fmtDate(s.verified_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </>
  );
}
