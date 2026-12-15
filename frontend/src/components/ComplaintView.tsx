import clsx from "clsx";
import { Building2, Check, Download, ExternalLink, FileText, ListChecks, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { bytes, CATEGORY_LABEL, fmtDate, STATUS, STATUS_FLOW } from "@/lib/format";
import type { Complaint } from "@/lib/types";
import { Card, DemoDataBadge, List, ModeBadge, Notice, SectionTitle, StatusBadge, VerifyBadge, useToast } from "./ui";

export function StatusStepper({ status }: { status: string }) {
  const terminal = status === "withdrawn";
  const flow = STATUS_FLOW.filter((s) => s !== "additional_info_required" || status === "additional_info_required");
  const idx = flow.indexOf(status);
  return (
    <div className="flex items-center overflow-x-auto pb-1">
      {flow.map((s, i) => {
        const done = !terminal && i < idx;
        const cur = !terminal && i === idx;
        return (
          <div key={s} className="flex items-center">
            <div className="flex flex-col items-center gap-1.5">
              <div className={clsx("grid h-7 w-7 place-items-center rounded-full text-[11px] font-bold ring-4 ring-ink-900 transition",
                done ? "bg-teal-500 text-ink-950" : cur ? "bg-gold-500 text-ink-950 shadow-[0_0_0_4px_rgba(201,165,76,.25)]" : "bg-white/10 text-mist-500")}>
                {done ? <Check size={13} /> : i + 1}
              </div>
              <span className={clsx("whitespace-nowrap text-[10.5px]", cur ? "text-gold-200" : done ? "text-mist-300" : "text-mist-500")}>{STATUS[s].label}</span>
            </div>
            {i < flow.length - 1 && <div className={clsx("mx-1 mb-5 h-0.5 w-8 rounded sm:w-12", done ? "bg-teal-500/70" : "bg-white/10")} />}
          </div>
        );
      })}
    </div>
  );
}

export function ComplaintBody({ c }: { c: Complaint }) {
  const toast = useToast();
  const dl = (id: number, name: string) => api.download(`/api/documents/${id}/file`, name).catch((e) => toast("error", e.message));
  return (
    <div className="grid gap-6 xl:grid-cols-3">
      <div className="space-y-6 xl:col-span-2">
        <Card>
          <div className="mb-5"><StatusStepper status={c.status} /></div>
          {c.status === "withdrawn" && <Notice tone="warn" className="mb-4">This complaint was withdrawn by the complainant.</Notice>}
          <div className="grid gap-4 text-sm sm:grid-cols-3">
            {[["Category", CATEGORY_LABEL[c.category ?? ""] ?? "—"], ["Incident date", fmtDate(c.incident_date)], ["Submitted", fmtDate(c.submitted_at, true)],
              ["Location", c.location || "—"], ["Involved party", c.involved_party || "—"], ["Assigned officer", c.assigned_officer?.full_name ?? "Awaiting assignment"]].map(([k, v]) => (
              <div key={k}><div className="label !mb-0.5">{k}</div><div className="text-mist-100">{v}</div></div>
            ))}
          </div>
          <div className="mt-6 divider pt-5">
            <div className="label">Description (as provided by the complainant)</div>
            <p dir="auto" className="whitespace-pre-wrap text-sm leading-relaxed text-mist-200">{c.description}</p>
          </div>
        </Card>

        {c.ai_summary && (
          <Card>
            <SectionTitle icon={<Sparkles size={16} />} action={<ModeBadge mode={c.ai_mode} />}>AI-generated summary</SectionTitle>
            <p className="text-sm leading-relaxed text-mist-200">{c.ai_summary}</p>
            {c.ai_suggested_category && c.ai_suggested_category !== c.category && <p className="mt-2 text-xs text-mist-500">AI suggested category: {CATEGORY_LABEL[c.ai_suggested_category]}</p>}
            <div className="mt-5"><div className="label flex items-center gap-1.5"><ListChecks size={13} /> Recommended next steps</div><List items={c.ai_next_steps} ordered /></div>
          </Card>
        )}

        {!!c.portals?.length && (
          <Card>
            <SectionTitle icon={<Building2 size={16} />}>Official channels you may consider</SectionTitle>
            <p className="mb-4 text-xs text-mist-500">JUSTICE AI cannot file with these bodies for you. Use their official portals directly.</p>
            <div className="grid gap-3 md:grid-cols-2">
              {c.portals.map((p) => (
                <div key={p.slug} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-4">
                  <div className="flex items-start justify-between gap-2"><div className="text-sm font-semibold text-white">{p.name}</div><VerifyBadge status={p.verification_status} /></div>
                  {p.phone && <div className="mt-1 text-xs text-mist-400">{p.phone}</div>}
                  <a href={p.complaint_url ?? p.website} target="_blank" rel="noreferrer noopener" className="mt-3 inline-flex items-center gap-1 text-xs text-teal-300 hover:underline">Open official portal <ExternalLink size={11} /></a>
                </div>
              ))}
            </div>
          </Card>
        )}
      </div>

      <div className="space-y-6">
        <Card>
          <SectionTitle icon={<FileText size={16} />}>Attachments</SectionTitle>
          {!c.documents?.length ? <p className="text-sm text-mist-500">No documents attached.</p> : (
            <ul className="space-y-2">
              {c.documents.map((d) => (
                <li key={d.id} className="flex items-center justify-between gap-2 rounded-xl border border-white/[0.06] bg-ink-950/40 px-3 py-2.5">
                  <div className="min-w-0"><div className="truncate text-sm text-mist-100">{d.original_filename}</div><div className="text-[11px] text-mist-500">{bytes(d.size_bytes)} · {fmtDate(d.uploaded_at)}</div></div>
                  <button className="rounded-lg p-2 text-mist-400 hover:bg-white/5 hover:text-teal-300" onClick={() => dl(d.id, d.original_filename)} aria-label="Download"><Download size={15} /></button>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card>
          <SectionTitle>Status history</SectionTitle>
          <ol className="relative space-y-5 border-l border-white/10 pl-5 rtl:border-l-0 rtl:border-r rtl:pl-0 rtl:pr-5">
            {[...(c.history ?? [])].reverse().map((h, i) => (
              <li key={i} className="relative">
                <span className={clsx("absolute -left-[25px] top-1 h-3 w-3 rounded-full ring-4 ring-ink-900 rtl:-right-[25px] rtl:left-auto", i === 0 ? "bg-gold-400" : "bg-teal-500/70")} />
                <div className="flex flex-wrap items-center gap-2"><StatusBadge status={h.to_status} /><span className="text-[11px] text-mist-500">{fmtDate(h.created_at, true)}</span></div>
                {h.note && <p className="mt-1.5 text-sm text-mist-300">{h.note}</p>}
                {h.changed_by && <p className="mt-0.5 text-[11px] text-mist-500">by {h.changed_by.full_name}</p>}
              </li>
            ))}
          </ol>
        </Card>
      </div>
    </div>
  );
}

export function ComplaintHeaderMeta({ c }: { c: Complaint }) {
  return (
    <span className="flex flex-wrap items-center gap-2">
      <span className="font-mono text-teal-300">{c.reference_no}</span><StatusBadge status={c.status} />{c.is_demo && <DemoDataBadge />}
    </span>
  );
}
