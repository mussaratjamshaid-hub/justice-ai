import { Plus, Search } from "lucide-react";
import { useState } from "react";
import { Card, DemoDataBadge, ErrorBox, Field, LoadingBlock, Modal, PageHeader, SectionTitle, Spinner, useToast } from "@/components/ui";
import { api, qs } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import type { User } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

const ROLES = [["citizen", "Citizen"], ["legal_professional", "Legal professional"], ["complaint_officer", "Complaint officer"], ["administrator", "Administrator"]];

export default function AdminUsers() {
  const toast = useToast();
  const [role, setRole] = useState("");
  const [q, setQ] = useState("");
  const { data, error, loading, reload } = useAsync(() => api.get<User[]>(`/api/admin/users${qs({ role, q })}`), [role, q]);
  const officers = useAsync(() => api.get<{ id: number; full_name: string; email: string; open_cases: number; resolved_cases: number; is_active: boolean }[]>("/api/admin/officers"));
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ email: "", full_name: "", role: "complaint_officer", temporary_password: "" });
  const [busy, setBusy] = useState(false);
  const update = async (u: User, body: object) => {
    try { await api.patch(`/api/admin/users/${u.id}`, body); toast("success", "User updated"); reload(); officers.reload(); } catch (e) { toast("error", (e as Error).message); }
  };
  return (
    <>
      <PageHeader eyebrow="Administration" title="Users & officers" actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus size={16} /> Add staff account</button>} />
      <Card className="mb-6">
        <SectionTitle>Complaint officer workload</SectionTitle>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {officers.data?.map((o) => (
            <div key={o.id} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-4">
              <div className="font-medium text-white">{o.full_name}</div><div className="truncate text-xs text-mist-500">{o.email}</div>
              <div className="mt-3 flex gap-4 text-sm"><span><b className="text-gold-200">{o.open_cases}</b> <span className="text-mist-500">open</span></span><span><b className="text-teal-200">{o.resolved_cases}</b> <span className="text-mist-500">resolved</span></span></div>
            </div>
          ))}
        </div>
      </Card>
      <div className="mb-4 flex flex-col gap-2 md:flex-row">
        <div className="relative flex-1"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-mist-500" /><input className="input pl-9" placeholder="Search name or email…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <select className="input md:w-56" value={role} onChange={(e) => setRole(e.target.value)}><option value="">All roles</option>{ROLES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      </div>
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock /> : (
        <div className="card overflow-x-auto"><table className="table">
          <thead><tr><th>User</th><th>Role</th><th>Email verified</th><th>Joined</th><th>Last login</th><th>Active</th></tr></thead>
          <tbody>{data?.map((u) => (
            <tr key={u.id}>
              <td><div className="font-medium text-white">{u.full_name} {u.is_demo && <DemoDataBadge />}</div><div className="text-xs text-mist-500">{u.email}</div></td>
              <td><select className="input !py-1.5 text-xs" value={u.role} onChange={(e) => update(u, { role: e.target.value })}>{ROLES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td>
              <td>{u.email_verified ? <span className="text-teal-300">Yes</span> : <span className="text-orange-300">No</span>}</td>
              <td className="text-xs">{fmtDate(u.created_at)}</td><td className="text-xs">{fmtDate(u.last_login_at, true)}</td>
              <td><input type="checkbox" className="h-4 w-4 accent-teal-500" checked={u.is_active} onChange={(e) => update(u, { is_active: e.target.checked })} /></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Create staff account"
        footer={<><button className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button><button className="btn-primary" disabled={busy} onClick={async () => {
          setBusy(true); try { await api.post("/api/admin/users", f); toast("success", "Staff account created"); setOpen(false); reload(); officers.reload(); } catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
        }}>{busy && <Spinner />} Create</button></>}>
        <div className="space-y-4">
          <Field label="Full name"><input className="input" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
          <Field label="Email"><input className="input" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
          <Field label="Role"><select className="input" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}><option value="complaint_officer">Complaint officer</option><option value="administrator">Administrator</option></select></Field>
          <Field label="Temporary password" hint="Share securely; ask the user to change it after first sign-in."><input className="input" type="password" value={f.temporary_password} onChange={(e) => setF({ ...f, temporary_password: e.target.value })} /></Field>
        </div>
      </Modal>
    </>
  );
}
