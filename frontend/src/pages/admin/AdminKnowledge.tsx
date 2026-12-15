import { BookOpen, Building2, FileUp, Plus, RefreshCw } from "lucide-react";
import { useRef, useState } from "react";
import { Card, ErrorBox, Field, LoadingBlock, Modal, Notice, PageHeader, Spinner, Tabs, VerifyBadge, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import type { Portal } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

interface Source {
  id: number; slug: string; title: string; jurisdiction: string; source_type: string; year: number | null; categories: string[]; official_url: string | null;
  verified_at: string | null; verification_status: string; notes: string | null; is_active: boolean; chunks: number; official_text_chunks: number; embedding_models: string[];
}
const TOPICS = ["family", "property", "employment", "consumer", "cybercrime", "tenancy", "harassment", "financial", "civil"];

function Sources() {
  const toast = useToast();
  const { data, error, loading, reload } = useAsync(() => api.get<Source[]>("/api/admin/legal-sources"));
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ slug: "", title: "", jurisdiction: "Federal", source_type: "statute", categories: [] as string[], year: "", official_url: "", verification_status: "unverified", notes: "", text: "" });
  const [busy, setBusy] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [uploadFor, setUploadFor] = useState<Source | null>(null);
  const go = async (k: string, fn: () => Promise<void>) => { setBusy(k); try { await fn(); } catch (e) { toast("error", (e as Error).message); } finally { setBusy(null); } };
  return (
    <>
      <Notice tone="info" className="mb-5">Upload the <b>official text</b> of a law (e.g. a PDF from pakistancode.gov.pk) to make it citable. It is chunked by section, embedded for retrieval and marked <i>Official text</i>. The assistant can only cite passages stored here.</Notice>
      <div className="mb-4 flex flex-wrap justify-end gap-2">
        <button className="btn-ghost" disabled={busy === "re"} onClick={() => go("re", async () => { const r = await api.post<{ reindexed_chunks: number; embedding_model: string }>("/api/admin/legal-sources/reindex"); toast("success", `Re-indexed ${r.reindexed_chunks} passages with ${r.embedding_model}`); reload(); })}>
          {busy === "re" ? <Spinner /> : <RefreshCw size={15} />} Re-index embeddings</button>
        <button className="btn-primary" onClick={() => setOpen(true)}><Plus size={15} /> Add source</button>
      </div>
      {error && <ErrorBox message={error} onRetry={reload} />}
      {loading && !data ? <LoadingBlock /> : (
        <div className="card overflow-x-auto"><table className="table">
          <thead><tr><th>Source</th><th>Jurisdiction</th><th>Status</th><th>Passages</th><th>Checked</th><th>Active</th><th /></tr></thead>
          <tbody>{data?.map((s) => (
            <tr key={s.id}>
              <td className="max-w-sm"><div className="font-medium text-white">{s.title}</div><div className="text-[11px] text-mist-500">{s.slug} · {s.embedding_models.join(", ")}</div></td>
              <td>{s.jurisdiction}</td>
              <td><select className="input !py-1 text-xs" value={s.verification_status} onChange={(e) => go("s", async () => { await api.patch(`/api/admin/legal-sources/${s.id}`, { verification_status: e.target.value }); reload(); })}>
                <option value="unverified">Unverified</option><option value="metadata_only">Metadata only</option><option value="verified_text" disabled={!s.official_text_chunks}>Official text</option></select>
                <div className="mt-1"><VerifyBadge status={s.verification_status} /></div></td>
              <td className="text-xs">{s.chunks} ({s.official_text_chunks} official)</td>
              <td className="text-xs">{fmtDate(s.verified_at)}</td>
              <td><input type="checkbox" className="h-4 w-4 accent-teal-500" checked={s.is_active} onChange={(e) => go("a", async () => { await api.patch(`/api/admin/legal-sources/${s.id}`, { is_active: e.target.checked }); reload(); })} /></td>
              <td><button className="btn-ghost btn-sm" onClick={() => { setUploadFor(s); fileRef.current?.click(); }}><FileUp size={12} /> Official text</button></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <input ref={fileRef} type="file" hidden accept=".pdf,.docx,.txt" onChange={(e) => {
        const file = e.target.files?.[0]; e.target.value = "";
        if (!file || !uploadFor) return;
        go("u", async () => { const fd = new FormData(); fd.append("file", file); await api.upload(`/api/admin/legal-sources/${uploadFor.id}/upload`, fd); toast("success", "Official text ingested and indexed"); reload(); });
      }} />
      <Modal open={open} onClose={() => setOpen(false)} wide title="Add legal source"
        footer={<><button className="btn-ghost" onClick={() => setOpen(false)}>Cancel</button><button className="btn-primary" disabled={busy === "c"} onClick={() => go("c", async () => {
          await api.post("/api/admin/legal-sources", { ...f, year: f.year ? Number(f.year) : null, official_url: f.official_url || null, notes: f.notes || null, text: f.text || null });
          toast("success", "Source added"); setOpen(false); reload();
        })}>{busy === "c" && <Spinner />} Save</button></>}>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Slug" hint="lowercase-with-dashes"><input className="input" value={f.slug} onChange={(e) => setF({ ...f, slug: e.target.value })} /></Field>
          <Field label="Title"><input className="input" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label="Jurisdiction"><select className="input" value={f.jurisdiction} onChange={(e) => setF({ ...f, jurisdiction: e.target.value })}>{["Federal", "Punjab", "Sindh", "Khyber Pakhtunkhwa", "Balochistan", "ICT"].map((x) => <option key={x}>{x}</option>)}</select></Field>
          <Field label="Type"><select className="input" value={f.source_type} onChange={(e) => setF({ ...f, source_type: e.target.value })}><option value="statute">Statute</option><option value="ordinance">Ordinance</option><option value="rules">Rules</option><option value="official_guidance">Official guidance</option></select></Field>
          <Field label="Year"><input className="input" value={f.year} onChange={(e) => setF({ ...f, year: e.target.value })} /></Field>
          <Field label="Official URL (https)"><input className="input" value={f.official_url} onChange={(e) => setF({ ...f, official_url: e.target.value })} /></Field>
          <div className="sm:col-span-2"><Field label="Topics"><div className="flex flex-wrap gap-1.5">{TOPICS.map((t) => (
            <button type="button" key={t} onClick={() => setF({ ...f, categories: f.categories.includes(t) ? f.categories.filter((x) => x !== t) : [...f.categories, t] })}
              className={`chip ${f.categories.includes(t) ? "border-teal-400/50 bg-teal-400/10 text-teal-100" : ""}`}>{t}</button>))}</div></Field></div>
          <Field label="Verification status"><select className="input" value={f.verification_status} onChange={(e) => setF({ ...f, verification_status: e.target.value })}><option value="unverified">Unverified</option><option value="metadata_only">Metadata only</option><option value="verified_text">Official text (paste below)</option></select></Field>
          <Field label="Notes"><input className="input" value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
          <div className="sm:col-span-2"><Field label="Official text (optional)" hint="Paste text copied from the official publication. Section headings are preserved."><textarea className="input min-h-[160px] font-mono text-xs" value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} /></Field></div>
        </div>
      </Modal>
    </>
  );
}

function Portals() {
  const toast = useToast();
  const { data, loading, reload } = useAsync(() => api.get<Portal[]>("/api/admin/portals"));
  const [edit, setEdit] = useState<Partial<Portal> | null>(null);
  const [busy, setBusy] = useState(false);
  const save = async () => {
    if (!edit) return;
    setBusy(true);
    const body = { ...edit, guidance: typeof edit.guidance === "string" ? (edit.guidance as string).split("\n").filter(Boolean) : edit.guidance ?? [], last_verified_at: edit.last_verified_at || null };
    try { if (edit.id) await api.put(`/api/admin/portals/${edit.id}`, body); else await api.post("/api/admin/portals", body); toast("success", "Directory updated"); setEdit(null); reload(); }
    catch (e) { toast("error", (e as Error).message); } finally { setBusy(false); }
  };
  return (
    <>
      <div className="mb-4 flex justify-end"><button className="btn-primary" onClick={() => setEdit({ categories: [], guidance: [], verification_status: "pending", jurisdiction: "Federal", is_active: true })}><Plus size={15} /> Add portal</button></div>
      {loading && !data ? <LoadingBlock /> : (
        <div className="card overflow-x-auto"><table className="table">
          <thead><tr><th>Organisation</th><th>Jurisdiction</th><th>Status</th><th>Last verified</th><th>Active</th><th /></tr></thead>
          <tbody>{data?.map((p) => (
            <tr key={p.id}><td><div className="font-medium text-white">{p.name}</div><div className="text-xs text-mist-500">{p.website}</div></td><td>{p.jurisdiction}</td>
              <td><VerifyBadge status={p.verification_status} /></td><td className="text-xs">{fmtDate(p.last_verified_at)}</td><td>{p.is_active ? "Yes" : "No"}</td>
              <td><button className="btn-ghost btn-sm" onClick={() => setEdit(p)}>Edit</button></td></tr>
          ))}</tbody>
        </table></div>
      )}
      <Modal open={!!edit} onClose={() => setEdit(null)} wide title={edit?.id ? "Edit directory entry" : "Add directory entry"}
        footer={<><button className="btn-ghost" onClick={() => setEdit(null)}>Cancel</button><button className="btn-primary" disabled={busy} onClick={save}>{busy && <Spinner />} Save</button></>}>
        {edit && <div className="grid gap-4 sm:grid-cols-2">
          {([["slug", "Slug"], ["name", "Name"], ["name_ur", "Name (Urdu)"], ["jurisdiction", "Jurisdiction"], ["website", "Official website"], ["complaint_url", "Complaint URL"], ["phone", "Phone"], ["email", "Email"], ["address", "Address"]] as const).map(([k, l]) => (
            <Field key={k} label={l}><input className="input" disabled={k === "slug" && !!edit.id} value={(edit[k] as string) ?? ""} onChange={(e) => setEdit({ ...edit, [k]: e.target.value || null })} /></Field>
          ))}
          <Field label="Categories (comma-separated)"><input className="input" value={(edit.categories ?? []).join(", ")} onChange={(e) => setEdit({ ...edit, categories: e.target.value.split(",").map((s) => s.trim()).filter(Boolean) })} /></Field>
          <div className="sm:col-span-2"><Field label="Eligibility"><textarea className="input" value={edit.eligibility ?? ""} onChange={(e) => setEdit({ ...edit, eligibility: e.target.value })} /></Field></div>
          <div className="sm:col-span-2"><Field label="Guidance (one per line)"><textarea className="input min-h-[90px]" value={Array.isArray(edit.guidance) ? edit.guidance.join("\n") : (edit.guidance as unknown as string) ?? ""} onChange={(e) => setEdit({ ...edit, guidance: e.target.value as unknown as string[] })} /></Field></div>
          <Field label="Verification"><select className="input" value={edit.verification_status} onChange={(e) => setEdit({ ...edit, verification_status: e.target.value as Portal["verification_status"] })}><option value="pending">Pending</option><option value="verified">Verified</option></select></Field>
          <Field label="Last verified on"><input type="date" className="input" value={edit.last_verified_at ?? ""} onChange={(e) => setEdit({ ...edit, last_verified_at: e.target.value })} /></Field>
          <div className="sm:col-span-2"><Field label="Verification source" hint="Required when marking verified: where and how the details were checked."><textarea className="input" value={edit.verification_source ?? ""} onChange={(e) => setEdit({ ...edit, verification_source: e.target.value })} /></Field></div>
          <label className="flex items-center gap-2 text-sm text-mist-300"><input type="checkbox" className="accent-teal-500" checked={edit.is_active ?? true} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} /> Active</label>
        </div>}
      </Modal>
    </>
  );
}

export default function AdminKnowledge() {
  const [tab, setTab] = useState<"sources" | "portals">("sources");
  return (
    <>
      <PageHeader eyebrow="Administration" title="Legal resources" subtitle="Curate the verified knowledge base used for retrieval and the official complaint portal directory." />
      <Tabs value={tab} onChange={setTab} tabs={[{ id: "sources", label: <><BookOpen size={15} /> Legal knowledge base</> }, { id: "portals", label: <><Building2 size={15} /> Portal directory</> }]} />
      <Card pad={false} className="border-none bg-transparent shadow-none">{tab === "sources" ? <Sources /> : <Portals />}</Card>
    </>
  );
}
