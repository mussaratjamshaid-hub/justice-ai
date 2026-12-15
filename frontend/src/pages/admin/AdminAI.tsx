import { Activity, AlertTriangle, Bot, Gauge, Timer } from "lucide-react";
import { useState } from "react";
import { BarsChart, TrendChart } from "@/components/Charts";
import { Card, ErrorBox, LoadingBlock, ModeBadge, Notice, PageHeader, SectionTitle, StatCard } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { useAsync } from "@/lib/useAsync";

interface Usage {
  mode: string; total_calls: number; by_feature: { feature: string; calls: number; errors: number; avg_latency_ms: number; live: number; demo: number }[];
  by_day: { date: string; count: number }[]; recent_errors: { feature: string; error: string; created_at: string }[]; prompts: string[];
}

export default function AdminAI() {
  const [days, setDays] = useState(30);
  const { data: d, error, loading, reload } = useAsync(() => api.get<Usage>(`/api/admin/ai-usage?days=${days}`), [days]);
  const errors = d?.by_feature.reduce((s, f) => s + f.errors, 0) ?? 0;
  const avg = d && d.by_feature.length ? Math.round(d.by_feature.reduce((s, f) => s + f.avg_latency_ms * f.calls, 0) / Math.max(d.total_calls, 1)) : 0;
  return (
    <>
      <PageHeader eyebrow="Administration" title="AI usage monitoring" actions={<select className="input w-40" value={days} onChange={(e) => setDays(Number(e.target.value))}><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option></select>} />
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !d ? <LoadingBlock rows={4} /> : d && (
        <div className="space-y-6">
          {d.mode !== "live" && <Notice tone="gold">The platform is running in <b>demo mode</b> because no GEMINI_API_KEY is configured. AI features use labelled deterministic heuristics. Set the key in the server environment to enable live Gemini responses.</Notice>}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Engine" value={<ModeBadge mode={d.mode} className="!text-sm" />} icon={<Bot size={18} />} />
            <StatCard label="AI calls" value={d.total_calls} icon={<Activity size={18} />} tone="gold" />
            <StatCard label="Average latency" value={`${avg} ms`} icon={<Timer size={18} />} tone="sky" />
            <StatCard label="Errors / fallbacks" value={errors} icon={<AlertTriangle size={18} />} tone="rose" />
          </div>
          <div className="grid gap-6 xl:grid-cols-2">
            <Card><SectionTitle icon={<Gauge size={16} />}>Calls per day</SectionTitle><TrendChart data={d.by_day.map((x) => ({ ...x, date: x.date.slice(5) }))} xKey="date" series={[{ key: "count", label: "Calls" }]} /></Card>
            <Card><SectionTitle>Calls by feature</SectionTitle><BarsChart data={d.by_feature} xKey="feature" yKey="calls" horizontal height={240} /></Card>
          </div>
          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2" pad={false}>
              <div className="card-pad pb-2"><SectionTitle>Feature breakdown</SectionTitle></div>
              <table className="table"><thead><tr><th>Feature</th><th>Calls</th><th>Live</th><th>Demo</th><th>Errors</th><th>Avg latency</th></tr></thead>
                <tbody>{d.by_feature.map((f) => <tr key={f.feature}><td className="font-mono text-xs text-white">{f.feature}</td><td>{f.calls}</td><td>{f.live}</td><td>{f.demo}</td><td>{f.errors}</td><td>{f.avg_latency_ms} ms</td></tr>)}</tbody></table>
            </Card>
            <Card>
              <SectionTitle>Prompt versions in use</SectionTitle>
              <div className="flex flex-wrap gap-1.5">{d.prompts.map((p) => <span key={p} className="chip font-mono">{p}</span>)}</div>
              <SectionTitle><span className="mt-6 block">Recent errors</span></SectionTitle>
              {d.recent_errors.length === 0 ? <p className="text-sm text-mist-500">No errors.</p> : <ul className="space-y-2">{d.recent_errors.map((e, i) => (
                <li key={i} className="rounded-lg border border-rose-400/20 bg-rose-500/[0.05] p-2.5 text-xs"><div className="text-rose-200">{e.feature} · {fmtDate(e.created_at, true)}</div><div className="mt-1 line-clamp-2 text-mist-400">{e.error}</div></li>
              ))}</ul>}
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
