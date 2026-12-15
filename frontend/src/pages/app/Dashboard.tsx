import { Bot, Briefcase, CalendarClock, CheckCircle2, Clock, FileStack, Inbox, MessageSquare, Plus, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { BarsChart, DonutChart, TrendChart } from "@/components/Charts";
import { Card, EmptyState, ErrorBox, LoadingBlock, PageHeader, SectionTitle, StatCard, StatusBadge } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { CATEGORY_LABEL, fmtDate, STATUS, timeAgo } from "@/lib/format";
import type { CaseRecord, Complaint, Consultation } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

interface Dash {
  totals: Record<string, number>;
  complaints_by_status: { status: string; count: number }[];
  complaints_by_category: { category: string; count: number }[];
  monthly_activity: { month: string; complaints: number; documents: number }[];
  recent_complaints: Complaint[];
  recent_cases: CaseRecord[];
  upcoming_consultations: Consultation[];
  recent_conversations: { id: number; title: string; topic: string | null; updated_at: string }[];
  recent_activity: { action: string; entity_type: string | null; created_at: string }[];
}

const ACTION_LABEL: Record<string, string> = {
  "complaint.create_draft": "Created a complaint draft", "complaint.submit": "Submitted a complaint", "complaint.update": "Updated a complaint",
  "complaint.withdraw": "Withdrew a complaint", "complaint.respond": "Responded to an information request", "document.upload": "Uploaded a document",
  "document.analyze": "Analysed a document", "case.create": "Created a case workspace", "case.update": "Edited a case workspace", "case.generate": "Regenerated case preparation",
  "timeline.add": "Added a timeline event", "timeline.ai_extract": "Extracted timeline with AI", "evidence.add": "Added evidence", "case.share": "Shared a case with a lawyer",
  "consultation.request": "Requested a consultation", "complaint.download_summary": "Downloaded a complaint summary", "case.briefing_pdf": "Exported a consultation briefing",
};

export default function Dashboard() {
  const { user } = useAuth();
  const { data, error, loading, reload } = useAsync(() => api.get<Dash>("/api/dashboard/citizen"));
  const first = user?.full_name.split(" ")[0];
  return (
    <>
      <PageHeader eyebrow="Your workspace" title={`Assalam-o-Alaikum, ${first}`} subtitle="Track complaints, prepare your case and get general legal information — all in one place."
        actions={<><Link to="/app/assistant" className="btn-ghost"><Bot size={16} /> Ask the assistant</Link><Link to="/app/complaints/new" className="btn-primary"><Plus size={16} /> New complaint</Link></>} />
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock rows={4} /> : data && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Total complaints" value={data.totals.complaints} icon={<Inbox size={18} />} hint={`${data.totals.drafts} draft(s) not submitted`} />
            <StatCard label="Active complaints" value={data.totals.active} icon={<Clock size={18} />} tone="gold" hint={data.totals.info_required ? `${data.totals.info_required} need your input` : "In progress"} delay={0.05} />
            <StatCard label="Resolved" value={data.totals.resolved} icon={<CheckCircle2 size={18} />} tone="sky" hint={`${data.totals.pending_review} pending review`} delay={0.1} />
            <StatCard label="Documents" value={data.totals.documents} icon={<FileStack size={18} />} tone="violet" hint={`${data.totals.cases} case workspace(s)`} delay={0.15} />
          </div>

          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2">
              <SectionTitle icon={<Sparkles size={16} />}>Activity over the last 6 months</SectionTitle>
              <TrendChart data={data.monthly_activity} xKey="month" series={[{ key: "complaints", label: "Complaints" }, { key: "documents", label: "Documents", color: "#D8B566" }]} />
            </Card>
            <Card>
              <SectionTitle>Complaints by status</SectionTitle>
              {data.complaints_by_status.length ? (
                <DonutChart data={data.complaints_by_status.map((s) => ({ name: STATUS[s.status]?.label ?? s.status, value: s.count }))} nameKey="name" valueKey="value" height={170} />
              ) : <p className="text-sm text-mist-500">No complaints yet.</p>}
            </Card>
          </div>

          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2" pad={false}>
              <div className="card-pad pb-0"><SectionTitle icon={<Inbox size={16} />} action={<Link to="/app/complaints" className="text-xs text-teal-300 hover:underline">View all</Link>}>Recent complaints</SectionTitle></div>
              {data.recent_complaints.length === 0 ? (
                <div className="p-6"><EmptyState icon={<Inbox />} title="No complaints yet" text="Register a complaint to get a reference number and recommended next steps." action={<Link to="/app/complaints/new" className="btn-primary">Register a complaint</Link>} /></div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="table">
                    <thead><tr><th>Reference</th><th>Title</th><th>Category</th><th>Status</th><th>Updated</th></tr></thead>
                    <tbody>
                      {data.recent_complaints.map((c) => (
                        <tr key={c.id}>
                          <td><Link className="font-mono text-xs text-teal-300 hover:underline" to={`/app/complaints/${c.id}`}>{c.reference_no}</Link></td>
                          <td className="max-w-[260px] truncate text-white">{c.title}</td>
                          <td>{CATEGORY_LABEL[c.category ?? ""] ?? "—"}</td>
                          <td><StatusBadge status={c.status} /></td>
                          <td className="text-xs text-mist-400">{timeAgo(c.updated_at ?? c.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
            <Card>
              <SectionTitle icon={<CalendarClock size={16} />}>Upcoming consultations</SectionTitle>
              {data.upcoming_consultations.length === 0 ? <p className="text-sm text-mist-500">No consultations scheduled. <Link className="link" to="/app/consultations">Request one</Link></p> : (
                <ul className="space-y-3">
                  {data.upcoming_consultations.map((c) => (
                    <li key={c.id} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3">
                      <div className="text-sm font-medium text-white">{c.topic}</div>
                      <div className="mt-1 text-xs text-gold-200">{fmtDate(c.scheduled_at, true)}</div>
                      <div className="text-xs text-mist-500">with {c.professional?.full_name}</div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card>
              <SectionTitle icon={<Briefcase size={16} />} action={<Link to="/app/cases" className="text-xs text-teal-300 hover:underline">All cases</Link>}>Case workspaces</SectionTitle>
              {data.recent_cases.length === 0 ? <p className="text-sm text-mist-500">Create a case workspace to organise your situation.</p> : (
                <ul className="space-y-2">{data.recent_cases.map((c) => (
                  <li key={c.id}><Link to={`/app/cases/${c.id}`} className="flex items-center justify-between rounded-xl px-3 py-2.5 transition hover:bg-white/[0.03]">
                    <span className="truncate text-sm text-white">{c.title}</span><span className="text-xs text-mist-500">{c.event_count} events</span></Link></li>
                ))}</ul>
              )}
            </Card>
            <Card>
              <SectionTitle icon={<MessageSquare size={16} />} action={<Link to="/app/assistant" className="text-xs text-teal-300 hover:underline">Open</Link>}>Recent AI conversations</SectionTitle>
              {data.recent_conversations.length === 0 ? <p className="text-sm text-mist-500">Ask your first question to the AI legal assistant.</p> : (
                <ul className="space-y-2">{data.recent_conversations.map((c) => (
                  <li key={c.id}><Link to={`/app/assistant?c=${c.id}`} className="block rounded-xl px-3 py-2.5 transition hover:bg-white/[0.03]">
                    <div className="truncate text-sm text-white">{c.title}</div><div className="text-xs text-mist-500">{CATEGORY_LABEL[c.topic ?? ""] ?? "General"} · {timeAgo(c.updated_at)}</div></Link></li>
                ))}</ul>
              )}
            </Card>
            <Card>
              <SectionTitle>Recent activity</SectionTitle>
              {data.recent_activity.length === 0 ? <p className="text-sm text-mist-500">Nothing yet.</p> : (
                <ol className="relative space-y-4 border-l border-white/10 pl-4 rtl:border-l-0 rtl:border-r rtl:pl-0 rtl:pr-4">
                  {data.recent_activity.map((a, i) => (
                    <li key={i} className="relative"><span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-teal-400 ring-4 ring-ink-900 rtl:-right-[21px] rtl:left-auto" />
                      <div className="text-sm text-mist-200">{ACTION_LABEL[a.action] ?? a.action}</div><div className="text-xs text-mist-500">{timeAgo(a.created_at)}</div></li>
                  ))}
                </ol>
              )}
            </Card>
          </div>
          {data.complaints_by_category.length > 0 && (
            <Card><SectionTitle>Complaints by category</SectionTitle><BarsChart data={data.complaints_by_category} xKey="category" yKey="count" height={200} /></Card>
          )}
        </div>
      )}
    </>
  );
}
