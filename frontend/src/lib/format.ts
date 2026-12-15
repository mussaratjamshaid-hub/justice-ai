export const fmtDate = (s?: string | null, withTime = false) => {
  if (!s) return "—";
  const d = new Date(s.length === 10 ? s + "T00:00:00" : s);
  if (isNaN(d.getTime())) return s;
  return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}) });
};

export const timeAgo = (s: string) => {
  const diff = (Date.now() - new Date(s).getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  if (diff < 86400 * 30) return `${Math.floor(diff / 86400)}d ago`;
  return fmtDate(s);
};

export const bytes = (n: number) => (n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1048576).toFixed(1)} MB`);

export const STATUS: Record<string, { label: string; cls: string }> = {
  draft: { label: "Draft", cls: "border-mist-500/30 bg-mist-500/10 text-mist-200" },
  submitted: { label: "Submitted", cls: "border-sky-400/30 bg-sky-400/10 text-sky-200" },
  under_review: { label: "Under review", cls: "border-amber-400/30 bg-amber-400/10 text-amber-200" },
  additional_info_required: { label: "Info required", cls: "border-orange-400/40 bg-orange-500/10 text-orange-200" },
  referred: { label: "Referred", cls: "border-violet-400/30 bg-violet-400/10 text-violet-200" },
  resolved: { label: "Resolved", cls: "border-teal-400/40 bg-teal-400/10 text-teal-200" },
  closed: { label: "Closed", cls: "border-white/15 bg-white/5 text-mist-300" },
  withdrawn: { label: "Withdrawn", cls: "border-rose-400/30 bg-rose-400/10 text-rose-200" },
  requested: { label: "Requested", cls: "border-sky-400/30 bg-sky-400/10 text-sky-200" },
  accepted: { label: "Accepted", cls: "border-amber-400/30 bg-amber-400/10 text-amber-200" },
  scheduled: { label: "Scheduled", cls: "border-teal-400/40 bg-teal-400/10 text-teal-200" },
  completed: { label: "Completed", cls: "border-white/15 bg-white/5 text-mist-300" },
  declined: { label: "Declined", cls: "border-rose-400/30 bg-rose-400/10 text-rose-200" },
  cancelled: { label: "Cancelled", cls: "border-rose-400/30 bg-rose-400/10 text-rose-200" },
  active: { label: "Active", cls: "border-teal-400/40 bg-teal-400/10 text-teal-200" },
  archived: { label: "Archived", cls: "border-white/15 bg-white/5 text-mist-300" },
};

export const STATUS_FLOW = ["draft", "submitted", "under_review", "additional_info_required", "referred", "resolved", "closed"];

export const CATEGORY_LABEL: Record<string, string> = {
  workplace: "Workplace", consumer: "Consumer", property: "Property", family: "Family", cybercrime: "Cybercrime",
  harassment: "Harassment", financial: "Financial", other: "Other", employment: "Employment", tenancy: "Tenancy", civil: "Civil",
};

export const VERIFY: Record<string, { label: string; cls: string }> = {
  verified_text: { label: "Official text", cls: "border-teal-400/40 bg-teal-400/10 text-teal-200" },
  metadata_only: { label: "Metadata verified · verify text", cls: "border-gold-400/40 bg-gold-500/10 text-gold-200" },
  unverified: { label: "Pending verification", cls: "border-orange-400/40 bg-orange-500/10 text-orange-200" },
  verified: { label: "Verified", cls: "border-teal-400/40 bg-teal-400/10 text-teal-200" },
  pending: { label: "Pending verification", cls: "border-orange-400/40 bg-orange-500/10 text-orange-200" },
  user_confirmed: { label: "User confirmed", cls: "border-teal-400/40 bg-teal-400/10 text-teal-200" },
  document_supported: { label: "Document supported", cls: "border-sky-400/40 bg-sky-400/10 text-sky-200" },
};

export const CHART_COLORS = ["#2DD4BF", "#D8B566", "#60A5FA", "#A78BFA", "#F472B6", "#FB923C", "#34D399", "#94A3B8"];
