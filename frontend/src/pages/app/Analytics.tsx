import { BarChart3, Briefcase, CalendarClock, CheckCircle2, Inbox, ShieldCheck } from "lucide-react";
import { BarsChart, DonutChart, TrendChart } from "@/components/Charts";
import { Card, EmptyState, ErrorBox, LoadingBlock, PageHeader, SectionTitle, StatCard } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AnalyticsData } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

const pretty = (s: string) => s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

export default function Analytics() {
  const { user } = useAuth();
  const isAdmin = user?.role === "administrator";
  const { data, error, loading, reload } = useAsync(
    () => api.get<AnalyticsData>(isAdmin ? "/api/analytics/admin" : "/api/analytics/overview?months=12"),
    [isAdmin],
  );

  return (
    <>
      <PageHeader eyebrow="Advanced analytics" title={isAdmin ? "Platform analytics" : "My analytics"}
        subtitle={isAdmin
          ? "Live aggregates counted from real platform records — complaints, cases, consultations and AI usage."
          : "Your own complaints, cases and consultations, counted from your real records."} />
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock rows={4} /> : !data ? null : data.totals.complaints === 0 && data.totals.cases === 0 ? (
        <EmptyState icon={<BarChart3 size={26} />} title="Nothing to analyse yet"
          text="Register a complaint or prepare a case and your statistics will appear here." />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Complaints" value={data.totals.complaints} hint={`${data.totals.submitted} submitted · ${data.totals.drafts} drafts`} icon={<Inbox size={18} />} />
            <StatCard label="Resolved / closed" value={data.totals.resolved_or_closed}
              hint={data.totals.resolution_rate_pct === null ? "No submitted complaints yet" : `${data.totals.resolution_rate_pct}% of submitted`} icon={<CheckCircle2 size={18} />} tone="gold" />
            <StatCard label="Cases" value={data.totals.cases} icon={<Briefcase size={18} />} tone="sky" />
            <StatCard label="Consultations" value={data.totals.consultations} icon={<CalendarClock size={18} />} tone="violet" />
          </div>

          <Card>
            <SectionTitle icon={<BarChart3 size={16} />}>Monthly trend (last 12 months)</SectionTitle>
            <TrendChart data={data.monthly_trend as unknown as Record<string, unknown>[]} xKey="month"
              series={[{ key: "complaints", label: "Complaints created" }, { key: "submitted", label: "Submitted" }, { key: "cases", label: "Cases" }]} />
          </Card>

          <div className="grid gap-6 xl:grid-cols-2">
            <Card>
              <SectionTitle>Complaints by category</SectionTitle>
              {data.complaints_by_category.length
                ? <BarsChart horizontal data={data.complaints_by_category as unknown as Record<string, unknown>[]} xKey="category" yKey="count" />
                : <p className="text-sm text-mist-500">No complaints yet.</p>}
            </Card>
            <Card>
              <SectionTitle>Complaint status distribution</SectionTitle>
              {data.complaints_by_status.length
                ? <DonutChart data={data.complaints_by_status.map((s) => ({ ...s, status: pretty(s.status) })) as unknown as Record<string, unknown>[]} nameKey="status" valueKey="count" />
                : <p className="text-sm text-mist-500">No complaints yet.</p>}
            </Card>
            <Card>
              <SectionTitle>Case status distribution</SectionTitle>
              {data.cases_by_status.length
                ? <DonutChart data={data.cases_by_status.map((s) => ({ ...s, status: pretty(s.status) })) as unknown as Record<string, unknown>[]} nameKey="status" valueKey="count" />
                : <p className="text-sm text-mist-500">No cases yet.</p>}
            </Card>
            <Card>
              <SectionTitle>Consultations by status</SectionTitle>
              {data.consultations_by_status.length
                ? <BarsChart data={data.consultations_by_status.map((s) => ({ ...s, status: pretty(s.status) })) as unknown as Record<string, unknown>[]} xKey="status" yKey="count" />
                : <p className="text-sm text-mist-500">No consultations yet.</p>}
            </Card>
          </div>

          {isAdmin && data.admin && (
            <Card>
              <SectionTitle icon={<ShieldCheck size={16} />}>Admin performance summary</SectionTitle>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <StatCard label="Users" value={data.admin.users_total} hint={`${data.admin.users_new_30d} new in last 30 days`} icon={<ShieldCheck size={18} />} />
                <StatCard label="Documents stored" value={data.admin.documents_total} icon={<Briefcase size={18} />} tone="sky" />
                <StatCard label="Unassigned open complaints" value={data.admin.unassigned_open_complaints}
                  hint={`${data.admin.active_assignments} active assignments`} icon={<Inbox size={18} />} tone="rose" />
                <StatCard label="AI calls (30 days)" value={data.admin.ai_calls_30d}
                  hint={`${data.admin.ai_failures_30d} failures · ${data.admin.complaints_new_30d} new complaints`} icon={<BarChart3 size={18} />} tone="gold" />
              </div>
            </Card>
          )}
          <p className="text-[11px] text-mist-500">Scope: {data.scope === "platform" ? "whole platform (admin)" : "your own records only"} · Generated {new Date(data.generated_at).toLocaleString()}</p>
        </div>
      )}
    </>
  );
}
