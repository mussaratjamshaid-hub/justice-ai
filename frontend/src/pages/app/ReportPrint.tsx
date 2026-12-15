import { Printer, Scale } from "lucide-react";
import { useParams } from "react-router-dom";
import { ErrorBox, LoadingBlock } from "@/components/ui";
import { api } from "@/lib/api";
import { bytes, fmtDate } from "@/lib/format";
import type { CaseRecord, Doc, TimelineEvent } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

interface Report {
  case: CaseRecord; topic_label: string; events: TimelineEvent[]; documents: Doc[]; general_procedures: string[];
  references: { title: string; jurisdiction: string; url: string | null; verification_status: string; verified_at: string | null }[]; generated_at: string; disclaimers: string[];
}

const H = ({ n, children }: { n: number; children: React.ReactNode }) => <h2 className="mb-2 mt-8 border-b border-white/10 pb-1.5 font-display text-lg font-semibold text-white">{n}. {children}</h2>;
const UL = ({ items }: { items?: string[] }) => items?.length ? <ul className="list-disc space-y-1 pl-5 text-sm text-mist-200">{items.map((x, i) => <li key={i}>{x}</li>)}</ul> : <p className="text-sm italic text-mist-500">None recorded</p>;

export default function ReportPrint() {
  const { id } = useParams();
  const { data: r, error, loading } = useAsync(() => api.get<Report>(`/api/cases/${id}/report`), [id]);
  if (loading) return <div className="p-10"><LoadingBlock rows={8} /></div>;
  if (error || !r) return <div className="p-10"><ErrorBox message={error ?? "Not found"} /></div>;
  const c = r.case;
  return (
    <div className="mx-auto max-w-4xl px-6 py-10">
      <div className="no-print mb-6 flex justify-end"><button className="btn-primary" onClick={() => window.print()}><Printer size={15} /> Print / Save as PDF</button></div>
      <article className="print-area card card-pad">
        <header className="flex items-start justify-between gap-6 border-b border-gold-500/30 pb-5">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.2em] text-gold-400"><Scale size={14} /> JUSTICE AI · Legal preparation report</div>
            <h1 className="h-display mt-2 text-3xl">{c.title}</h1>
            <p className="mt-1 text-sm text-mist-400">{r.topic_label} · Case #{c.id} · Generated {fmtDate(r.generated_at, true)}</p>
          </div>
        </header>
        <div className="mt-5 rounded-xl border border-gold-500/30 bg-gold-500/[0.06] p-4 text-xs leading-relaxed text-gold-100">
          This report is <b>not a legal filing</b>, has <b>not</b> been submitted to any court or government body, and is <b>not a professional legal opinion</b>. Facts are as provided by the user; AI-extracted items are unverified.
        </div>
        <H n={1}>Case details (user-provided)</H>
        <p dir="auto" className="whitespace-pre-wrap text-sm leading-relaxed text-mist-200">{c.situation}</p>
        <H n={2}>AI-generated summary {c.ai_mode && c.ai_mode !== "live" ? "(demo mode)" : ""}</H>
        <p className="text-sm text-mist-200">{c.overview || "—"}</p>
        <div className="mt-3"><UL items={c.main_issues} /></div>
        <H n={3}>Incident timeline</H>
        {r.events.length ? (
          <table className="table"><thead><tr><th>Date</th><th>Event</th><th>Category</th><th>Verification</th></tr></thead>
            <tbody>{r.events.map((e) => <tr key={e.id}><td className="whitespace-nowrap">{e.event_date ?? e.date_text ?? "Undated"}</td><td>{e.title}</td><td className="capitalize">{e.category}</td><td>{e.verification_status.replace("_", " ")}</td></tr>)}</tbody></table>
        ) : <p className="text-sm italic text-mist-500">No events recorded.</p>}
        <H n={4}>Document inventory</H>
        {r.documents.length ? (
          <table className="table"><thead><tr><th>File</th><th>Category</th><th>Uploaded</th><th>Size</th></tr></thead>
            <tbody>{r.documents.map((d) => <tr key={d.id}><td>{d.original_filename}</td><td>{d.category}</td><td>{fmtDate(d.uploaded_at)}</td><td>{bytes(d.size_bytes)}</td></tr>)}</tbody></table>
        ) : <p className="text-sm italic text-mist-500">No documents uploaded.</p>}
        <H n={5}>Questions for a qualified lawyer</H><UL items={c.lawyer_questions} />
        <H n={6}>General procedural information (editorial, not case-specific)</H><UL items={r.general_procedures} />
        <H n={7}>References requiring verification</H>
        <UL items={r.references.map((x) => `${x.title} (${x.jurisdiction}) — ${x.verification_status.replace("_", " ")}${x.url ? ` — ${x.url}` : ""}`)} />
        <H n={8}>Important disclaimers</H><UL items={r.disclaimers} />
      </article>
    </div>
  );
}
