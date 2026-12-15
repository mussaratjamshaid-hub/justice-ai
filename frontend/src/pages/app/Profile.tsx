import { BadgeCheck, Download, KeyRound, Shield, Trash2, User as UserIcon } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Card, Field, Modal, Notice, PageHeader, SectionTitle, Spinner, VerifyBadge, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import type { User } from "@/lib/types";

export default function Profile() {
  const { user, setUser, logout } = useAuth();
  const { setLang } = useI18n();
  const toast = useToast();
  const nav = useNavigate();
  const p = user!.profile;
  const [f, setF] = useState({ full_name: user!.full_name, phone: p?.phone ?? "", city: p?.city ?? "", province: p?.province ?? "", organization: p?.organization ?? "", bio: p?.bio ?? "", preferred_language: user!.preferred_language });
  const [pw, setPw] = useState({ current_password: "", new_password: "" });
  const [pro, setPro] = useState({ bar_council: p?.bar_council ?? "", bar_enrollment_no: p?.bar_enrollment_no ?? "", specializations: (p?.specializations ?? []).join(", ") });
  const [del, setDel] = useState(false);
  const [delPw, setDelPw] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  const run = async (key: string, fn: () => Promise<void>) => { setBusy(key); try { await fn(); } catch (e) { toast("error", (e as Error).message); } finally { setBusy(null); } };
  const patch = (body: object, msg = "Saved") => run("p", async () => { setUser(await api.patch<User>("/api/users/me", body)); toast("success", msg); });

  return (
    <>
      <PageHeader title="Profile & privacy" subtitle="Manage your account, consent and data." />
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Card>
            <SectionTitle icon={<UserIcon size={16} />}>Personal details</SectionTitle>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Full name"><input className="input" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
              <Field label="Email"><input className="input opacity-60" value={user!.email} disabled /></Field>
              <Field label="Phone"><input className="input" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></Field>
              <Field label="Preferred language"><select className="input" value={f.preferred_language} onChange={(e) => setF({ ...f, preferred_language: e.target.value as "en" | "ur" })}><option value="en">English</option><option value="ur">اردو</option></select></Field>
              <Field label="City"><input className="input" value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} /></Field>
              <Field label="Province"><select className="input" value={f.province} onChange={(e) => setF({ ...f, province: e.target.value })}>
                <option value="">—</option>{["Punjab", "Sindh", "Khyber Pakhtunkhwa", "Balochistan", "Islamabad Capital Territory", "Gilgit-Baltistan", "Azad Jammu & Kashmir"].map((x) => <option key={x}>{x}</option>)}</select></Field>
              {user!.role === "legal_professional" && <>
                <Field label="Organisation / chambers"><input className="input" value={f.organization} onChange={(e) => setF({ ...f, organization: e.target.value })} /></Field>
                <div className="sm:col-span-2"><Field label="Professional bio"><textarea className="input min-h-[90px]" value={f.bio} onChange={(e) => setF({ ...f, bio: e.target.value })} /></Field></div>
              </>}
            </div>
            <div className="mt-5 flex justify-end"><button className="btn-primary" disabled={busy === "p"} onClick={() => { setLang(f.preferred_language); patch({ ...f, phone: f.phone || null }); }}>{busy === "p" && <Spinner />} Save changes</button></div>
          </Card>

          {user!.role === "legal_professional" && (
            <Card>
              <SectionTitle icon={<BadgeCheck size={16} />} action={<VerifyBadge status={p?.professional_status === "verified" ? "verified" : "pending"} />}>Professional verification</SectionTitle>
              {p?.professional_status === "verified" ? <Notice tone="success">Your professional status is verified. Citizens can share cases and request consultations with you.</Notice>
                : p?.professional_status === "rejected" ? <Notice tone="warn">Your verification was not approved. Update your details and resubmit.</Notice>
                : <Notice tone="gold">Submit your bar enrolment details. An administrator will verify them before you receive verified professional status.</Notice>}
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <Field label="Bar council"><input className="input" value={pro.bar_council} onChange={(e) => setPro({ ...pro, bar_council: e.target.value })} placeholder="e.g. Punjab Bar Council" /></Field>
                <Field label="Enrolment number"><input className="input" value={pro.bar_enrollment_no} onChange={(e) => setPro({ ...pro, bar_enrollment_no: e.target.value })} /></Field>
                <div className="sm:col-span-2"><Field label="Specialisations" hint="Comma-separated, e.g. family, employment, property"><input className="input" value={pro.specializations} onChange={(e) => setPro({ ...pro, specializations: e.target.value })} /></Field></div>
              </div>
              <div className="mt-5 flex justify-end"><button className="btn-primary" disabled={busy === "v"} onClick={() => run("v", async () => {
                setUser(await api.post<User>("/api/users/me/professional-verification", { ...pro, specializations: pro.specializations.split(",").map((s) => s.trim()).filter(Boolean) })); toast("success", "Submitted for verification");
              })}>{busy === "v" && <Spinner />} Submit for verification</button></div>
            </Card>
          )}

          <Card>
            <SectionTitle icon={<KeyRound size={16} />}>Change password</SectionTitle>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Current password"><input type="password" className="input" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} /></Field>
              <Field label="New password" hint="8+ chars with upper, lower case and a number"><input type="password" className="input" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} /></Field>
            </div>
            <div className="mt-5 flex justify-end"><button className="btn-ghost" disabled={busy === "pw" || !pw.current_password || !pw.new_password} onClick={() => run("pw", async () => { await api.post("/api/users/me/password", pw); setPw({ current_password: "", new_password: "" }); toast("success", "Password changed"); })}>Update password</button></div>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <SectionTitle icon={<Shield size={16} />}>Privacy & consent</SectionTitle>
            <label className="flex items-start justify-between gap-4 rounded-xl border border-white/[0.06] bg-ink-950/40 p-4">
              <span><span className="block text-sm font-medium text-white">AI processing consent</span><span className="text-xs text-mist-400">Allow JUSTICE AI to process the information you share with its AI engine.</span></span>
              <input type="checkbox" className="mt-1 h-5 w-5 accent-teal-500" checked={!!p?.ai_processing_consent} onChange={(e) => patch({ ai_processing_consent: e.target.checked }, e.target.checked ? "Consent given" : "Consent withdrawn")} />
            </label>
            <label className="mt-3 flex items-start justify-between gap-4 rounded-xl border border-white/[0.06] bg-ink-950/40 p-4">
              <span><span className="block text-sm font-medium text-white">Email notifications</span><span className="text-xs text-mist-400">Status updates and reminders (when email is configured).</span></span>
              <input type="checkbox" className="mt-1 h-5 w-5 accent-teal-500" checked={!!p?.notify_email} onChange={(e) => patch({ notify_email: e.target.checked })} />
            </label>
          </Card>
          <Card>
            <SectionTitle>Your data</SectionTitle>
            <p className="mb-4 text-sm text-mist-400">Download a copy of everything you've stored, or permanently delete your account.</p>
            <button className="btn-ghost w-full" onClick={() => run("x", async () => {
              const data = await api.get<object>("/api/users/me/export");
              const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
              const a = document.createElement("a"); a.href = url; a.download = "justice-ai-my-data.json"; a.click(); URL.revokeObjectURL(url);
            })}><Download size={15} /> Export my data</button>
            <button className="btn-danger mt-3 w-full" onClick={() => setDel(true)}><Trash2 size={15} /> Delete my account</button>
          </Card>
        </div>
      </div>
      <Modal open={del} onClose={() => setDel(false)} title="Delete your account permanently?"
        footer={<><button className="btn-ghost" onClick={() => setDel(false)}>Cancel</button><button className="btn-danger" disabled={!delPw || busy === "d"} onClick={() => run("d", async () => { await api.del("/api/users/me", { password: delPw }); logout(); nav("/"); })}>{busy === "d" && <Spinner />} Delete everything</button></>}>
        <p className="text-sm text-mist-300">Your documents, cases, conversations and notifications will be deleted. Complaints still under official review will be anonymised rather than deleted. This cannot be undone.</p>
        <div className="mt-4"><Field label="Confirm with your password"><input type="password" className="input" value={delPw} onChange={(e) => setDelPw(e.target.value)} /></Field></div>
      </Modal>
    </>
  );
}
