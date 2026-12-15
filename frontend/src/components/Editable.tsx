import { Check, Pencil, Plus, X } from "lucide-react";
import { useEffect, useState } from "react";
import { List } from "./ui";

/** A list of strings the user can edit inline (AI output is always editable). */
export function EditableList({ items, onSave, readOnly, empty, ordered }: { items: string[]; onSave: (v: string[]) => Promise<void>; readOnly?: boolean; empty?: string; ordered?: boolean }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<string[]>(items);
  const [busy, setBusy] = useState(false);
  useEffect(() => setDraft(items), [items]);
  if (!editing)
    return (
      <div className="group relative">
        <List items={items} empty={empty} ordered={ordered} />
        {!readOnly && (
          <button onClick={() => setEditing(true)} className="mt-3 inline-flex items-center gap-1.5 text-xs text-mist-500 transition hover:text-teal-300">
            <Pencil size={12} /> Edit
          </button>
        )}
      </div>
    );
  return (
    <div className="space-y-2">
      {draft.map((v, i) => (
        <div key={i} className="flex gap-2">
          <textarea dir="auto" rows={1} className="input min-h-[40px] flex-1 resize-y py-2" value={v} onChange={(e) => setDraft(draft.map((x, j) => (j === i ? e.target.value : x)))} />
          <button className="rounded-lg p-2 text-mist-500 hover:bg-white/5 hover:text-rose-300" onClick={() => setDraft(draft.filter((_, j) => j !== i))} aria-label="Remove"><X size={15} /></button>
        </div>
      ))}
      <div className="flex flex-wrap gap-2 pt-1">
        <button className="btn-ghost btn-sm" onClick={() => setDraft([...draft, ""])}><Plus size={13} /> Add item</button>
        <span className="flex-1" />
        <button className="btn-ghost btn-sm" onClick={() => { setDraft(items); setEditing(false); }}>Cancel</button>
        <button className="btn-primary btn-sm" disabled={busy} onClick={async () => { setBusy(true); try { await onSave(draft.map((x) => x.trim()).filter(Boolean)); setEditing(false); } finally { setBusy(false); } }}>
          <Check size={13} /> Save
        </button>
      </div>
    </div>
  );
}

export function EditableText({ value, onSave, readOnly, placeholder }: { value: string; onSave: (v: string) => Promise<void>; readOnly?: boolean; placeholder?: string }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  if (!editing)
    return (
      <div>
        <p dir="auto" className="whitespace-pre-wrap text-sm leading-relaxed text-mist-200">{value || <span className="italic text-mist-500">{placeholder}</span>}</p>
        {!readOnly && <button onClick={() => setEditing(true)} className="mt-3 inline-flex items-center gap-1.5 text-xs text-mist-500 hover:text-teal-300"><Pencil size={12} /> Edit</button>}
      </div>
    );
  return (
    <div className="space-y-2">
      <textarea dir="auto" className="input min-h-[140px]" value={draft} onChange={(e) => setDraft(e.target.value)} />
      <div className="flex justify-end gap-2">
        <button className="btn-ghost btn-sm" onClick={() => { setDraft(value); setEditing(false); }}>Cancel</button>
        <button className="btn-primary btn-sm" onClick={async () => { await onSave(draft); setEditing(false); }}><Check size={13} /> Save</button>
      </div>
    </div>
  );
}
