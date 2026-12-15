import clsx from "clsx";
import { Bell, CheckCheck, ClipboardList, Mail, Settings2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Card, EmptyState, ErrorBox, LoadingBlock, PageHeader, SectionTitle, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate, timeAgo } from "@/lib/format";
import type { Notification, NotificationPrefs, PendingTask } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

const PREF_ROWS: { key: keyof NotificationPrefs; label: string; hint: string }[] = [
  { key: "complaint_updates", label: "Complaint updates", hint: "Status changes and submissions for your complaints" },
  { key: "consultation_reminders", label: "Consultation reminders", hint: "Requests, schedule changes and upcoming-meeting reminders" },
  { key: "pending_tasks", label: "Pending tasks", hint: "Draft complaints, missing case information and upcoming consultations" },
];

export default function Notifications() {
  const nav = useNavigate();
  const toast = useToast();
  const prefs = useAsync(() => api.get<NotificationPrefs>("/api/notifications/preferences"));
  const tasks = useAsync(() => api.get<{ enabled: boolean; items: PendingTask[] }>("/api/notifications/pending-tasks"));
  const [savingPref, setSavingPref] = useState<string | null>(null);
  const togglePref = async (key: keyof NotificationPrefs, value: boolean) => {
    setSavingPref(key);
    try {
      prefs.setData(await api.put<NotificationPrefs>("/api/notifications/preferences", { [key]: value }));
      toast("success", "Notification preferences saved.");
      tasks.reload();
    } catch (e) { toast("error", (e as Error).message); } finally { setSavingPref(null); }
  };
  const { data, error, loading, reload } = useAsync(() => api.get<{ unread: number; items: Notification[] }>("/api/notifications?limit=200"));
  return (
    <>
      <PageHeader title="Notifications" subtitle={data ? `${data.unread} unread` : undefined}
        actions={<button className="btn-ghost" onClick={async () => { await api.post("/api/notifications/read-all"); reload(); }}><CheckCheck size={16} /> Mark all read</button>} />
      {error && <ErrorBox message={error} onRetry={reload} />}
      <div className="mb-6 grid gap-6 xl:grid-cols-2">
        <Card>
          <SectionTitle icon={<Settings2 size={16} />}>Notification preferences</SectionTitle>
          {prefs.error && <ErrorBox message={prefs.error} onRetry={prefs.reload} />}
          {prefs.loading && !prefs.data ? <LoadingBlock rows={2} /> : (
            <ul className="divide-y divide-white/[0.05]">
              {PREF_ROWS.map((row) => (
                <li key={row.key} className="flex items-center justify-between gap-4 py-3">
                  <span><span className="block text-sm font-medium text-mist-100">{row.label}</span>
                  <span className="block text-xs text-mist-500">{row.hint}</span></span>
                  <button role="switch" aria-checked={!!prefs.data?.[row.key]} disabled={!prefs.data || savingPref === row.key}
                    onClick={() => togglePref(row.key, !prefs.data?.[row.key])}
                    className={clsx("relative h-6 w-11 shrink-0 rounded-full transition disabled:opacity-50", prefs.data?.[row.key] ? "bg-teal-500" : "bg-white/10")}>
                    <span className={clsx("absolute top-0.5 h-5 w-5 rounded-full bg-white transition-all", prefs.data?.[row.key] ? "left-[22px]" : "left-0.5")} />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 text-[11px] leading-relaxed text-mist-500">Turning a category off stops new notifications of that kind. Account-security messages are always sent.</p>
        </Card>
        <Card>
          <SectionTitle icon={<ClipboardList size={16} />}>Pending tasks</SectionTitle>
          {tasks.error && <ErrorBox message={tasks.error} onRetry={tasks.reload} />}
          {tasks.loading && !tasks.data ? <LoadingBlock rows={2} />
            : tasks.data && !tasks.data.enabled ? <p className="text-sm text-mist-500">Pending-task notifications are turned off in your preferences.</p>
            : !tasks.data?.items.length ? <p className="text-sm text-mist-500">Nothing pending — no draft complaints, missing case information or upcoming consultations.</p>
            : (<ul className="divide-y divide-white/[0.05]">{tasks.data.items.map((t, i) => (
                <li key={i}><button onClick={() => nav(t.link)} className="w-full py-3 text-left transition hover:bg-white/[0.02]">
                  <span className="block text-sm font-medium text-mist-100">{t.title}</span>
                  <span className="mt-0.5 block text-xs text-mist-400">{t.detail}</span>
                </button></li>))}</ul>)}
        </Card>
      </div>
      {loading && !data ? <LoadingBlock /> : !data?.items.length ? <EmptyState icon={<Bell />} title="No notifications" text="Complaint updates, document confirmations and consultation reminders will appear here." /> : (
        <div className="card divide-y divide-white/[0.05]">
          {data.items.map((n) => (
            <button key={n.id} onClick={async () => { if (!n.read) await api.post(`/api/notifications/${n.id}/read`); if (n.link) nav(n.link); else reload(); }}
              className={clsx("flex w-full gap-4 px-5 py-4 text-left transition hover:bg-white/[0.02]", !n.read && "bg-teal-400/[0.03]")}>
              <span className={clsx("mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full", n.read ? "bg-white/10" : "bg-teal-400 shadow-[0_0_10px_rgba(45,212,191,.6)]")} />
              <span className="min-w-0 flex-1">
                <span className="flex flex-wrap items-center justify-between gap-2"><span className="font-medium text-white">{n.title}</span><span className="text-xs text-mist-500" title={fmtDate(n.created_at, true)}>{timeAgo(n.created_at)}</span></span>
                {n.body && <span className="mt-0.5 block whitespace-pre-line text-sm text-mist-400">{n.body}</span>}
                <span className="mt-1.5 flex gap-2 text-[11px] text-mist-500"><span className="capitalize">{n.type.replace(/_/g, " ")}</span>{n.emailed && <span className="flex items-center gap-1"><Mail size={11} /> emailed</span>}</span>
              </span>
            </button>
          ))}
        </div>
      )}
    </>
  );
}
