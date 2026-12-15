import { Activity, AlertTriangle, BadgeCheck, Briefcase, FileStack, Inbox, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { BarsChart, DonutChart, TrendChart } from "@/components/Charts";
import { Card, ErrorBox, LoadingBlock, ModeBadge, PageHeader, SectionTitle, StatCard } from "@/components/ui";
import { api } from "@/lib/api";
import { CATEGORY_LABEL, STATUS } from "@/lib/format";
import { useAsync } from "@/lib/useAsync";

interface Overview {
  users_total: number; users_by_role: Record<string, number>; complaints_total: number; complaints_by_status: Record<string, number>; complaints_by_category: Record<string, number>;
  unassigned_complaints: number; pending_reviews: number; submissions_last_30_days: { date: string; count: number }[]; cases_total: number; documents_total: number;
  consultations_total: number; pending_professional_verifications: number; ai_mode: string;
}
const ROLE: Record<string, string> = { citizen: "Citizens", legal_professional: "Legal professionals", complaint_officer: "Complaint officers", administrator: "Administrators" };

export default function AdminOverview() {
  const { data: d, error, loading, reload } = useAsync(() => api.get<Overview>("/api/admin/overview"));
  return (
    <>
      <PageHeader eyebrow="Administration" title="Platform overview" subtitle="Aggregate statistics only. Private complaint narratives and documents are not shown here." actions={d && <ModeBadge mode={d.ai_mode} />} />
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !d ? <LoadingBlock rows={5} /> : d && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Registered users" value={d.users_total} icon={<Users size={18} />} />
            <StatCard label="Complaints submitted" value={d.complaints_total} icon={<Inbox size={18} />} tone="gold" hint={`${d.pending_reviews} pending review`} />
            <StatCard label="Unassigned complaints" value={d.unassigned_complaints} icon={<AlertTriangle size={18} />} tone="rose" hint="Need an officer" />
            <StatCard label="Pro verifications" value={d.pending_professional_verifications} icon={<BadgeCheck size={18} />} tone="violet" hint="Awaiting review" />
          </div>
          {(d.unassigned_complaints > 0 || d.pending_professional_verifications > 0) && (
            <div className="flex flex-wrap gap-3">
              {d.unassigned_complaints > 0 && <Link to="/app/admin/complaints?unassigned=1" className="btn-gold">Assign {d.unassigned_complaints} complaint(s)</Link>}
              {d.pending_professional_verifications > 0 && <Link to="/app/admin/professionals" className="btn-ghost">Review professionals</Link>}
            </div>
          )}
          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2"><SectionTitle icon={<Activity size={16} />}>Complaint submissions · last 30 days</SectionTitle>
              <TrendChart data={d.submissions_last_30_days.map((x) => ({ ...x, date: x.date.slice(5) }))} xKey="date" series={[{ key: "count", label: "Submissions" }]} /></Card>
            <Card><SectionTitle>Complaint status</SectionTitle>
              <DonutChart data={Object.entries(d.complaints_by_status).filter(([k]) => k !== "draft").map(([k, v]) => ({ name: STATUS[k]?.label ?? k, value: v }))} nameKey="name" valueKey="value" height={170} /></Card>
          </div>
          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2"><SectionTitle>Complaint category analytics</SectionTitle>
              <BarsChart data={Object.entries(d.complaints_by_category).map(([k, v]) => ({ category: CATEGORY_LABEL[k] ?? k, count: v }))} xKey="category" yKey="count" /></Card>
            <Card><SectionTitle>Users by role</SectionTitle>
              <ul className="space-y-3">{Object.entries(d.users_by_role).map(([k, v]) => (
                <li key={k}><div className="mb-1 flex justify-between text-sm"><span className="text-mist-300">{ROLE[k] ?? k}</span><span className="font-semibold text-white">{v}</span></div>
                  <div className="h-1.5 rounded-full bg-white/5"><div className="h-full rounded-full bg-gradient-to-r from-teal-500 to-gold-400" style={{ width: `${(v / Math.max(d.users_total, 1)) * 100}%` }} /></div></li>
              ))}</ul>
              <div className="mt-6 grid grid-cols-3 gap-2 text-center">
                {[[<Briefcase size={15} key="b" />, d.cases_total, "Cases"], [<FileStack size={15} key="f" />, d.documents_total, "Documents"], [<Activity size={15} key="a" />, d.consultations_total, "Consults"]].map(([ic, n, l], i) => (
                  <div key={i} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3"><div className="mx-auto w-fit text-teal-300">{ic}</div><div className="mt-1 font-display text-xl text-white">{n}</div><div className="text-[11px] text-mist-500">{l}</div></div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
