import { BadgeCheck, XCircle } from "lucide-react";
import { useState } from "react";
import { Card, EmptyState, ErrorBox, LoadingBlock, PageHeader, Tabs, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import type { User } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export default function AdminProfessionals() {
  const toast = useToast();
  const [tab, setTab] = useState<"pending" | "verified" | "rejected">("pending");
  const { data, error, loading, reload } = useAsync(() => api.get<User[]>(`/api/admin/professionals?status_=${tab}`), [tab]);
  const decide = async (u: User, decision: "verified" | "rejected") => {
    try { await api.post(`/api/admin/professionals/${u.id}/decision`, { decision }); toast("success", `Marked ${decision}`); reload(); } catch (e) { toast("error", (e as Error).message); }
  };
  return (
    <>
      <PageHeader eyebrow="Administration" title="Professional verification" subtitle="Verify bar enrolment details against the relevant bar council's records before approving. Approval is logged." />
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "pending", label: "Pending" }, { id: "verified", label: "Verified" }, { id: "rejected", label: "Rejected" }]} />
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock /> : !data?.length ? <EmptyState icon={<BadgeCheck />} title={`No ${tab} professionals`} /> : (
        <div className="grid gap-4 lg:grid-cols-2">
          {data.map((u) => (
            <Card key={u.id}>
              <div className="flex items-start justify-between"><div><div className="font-semibold text-white">{u.full_name}</div><div className="text-xs text-mist-500">{u.email} · joined {fmtDate(u.created_at)}</div></div></div>
              <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
                <div><dt className="label !mb-0.5">Bar council</dt><dd className="text-mist-100">{u.profile?.bar_council || <span className="text-orange-300">Not provided</span>}</dd></div>
                <div><dt className="label !mb-0.5">Enrolment no.</dt><dd className="text-mist-100">{u.profile?.bar_enrollment_no || <span className="text-orange-300">Not provided</span>}</dd></div>
                <div className="col-span-2"><dt className="label !mb-0.5">Specialisations</dt><dd className="text-mist-100">{u.profile?.specializations?.join(", ") || "—"}</dd></div>
              </dl>
              {tab !== "verified" && <div className="mt-5 flex gap-2">
                <button className="btn-primary btn-sm" disabled={!u.profile?.bar_enrollment_no} onClick={() => decide(u, "verified")}><BadgeCheck size={13} /> Verify</button>
                {tab === "pending" && <button className="btn-danger btn-sm" onClick={() => decide(u, "rejected")}><XCircle size={13} /> Reject</button>}
              </div>}
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
