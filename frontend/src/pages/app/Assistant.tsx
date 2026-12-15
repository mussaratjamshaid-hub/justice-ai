import clsx from "clsx";
import { motion } from "framer-motion";
import {
  AlertTriangle, BookMarked, Bot, ChevronDown, ExternalLink, HelpCircle, Lightbulb, ListChecks, MessageSquarePlus, Scale, Send, ShieldAlert, Trash2, User as UserIcon,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAiConsent } from "@/components/Consent";
import VoiceInput from "@/components/VoiceInput";
import { Confirm, List, ModeBadge, Spinner, VerifyBadge, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { LegalAnswer, Message } from "@/lib/types";

interface Conv { id: number; title: string; topic: string | null; updated_at: string; message_count: number }

const SUGGESTIONS = [
  "My employer has not paid my salary for three months. What are my options?",
  "Someone created a fake Instagram account with my photos and is blackmailing me.",
  "The shop refuses to replace a defective refrigerator still under warranty.",
  "My landlord won't return my security deposit after I moved out.",
  "میرے شوہر نے طلاق دے دی ہے، حق مہر اور بچوں کی حضانت کا کیا ہوگا؟",
];

function Section({ icon, title, children, tone = "teal" }: { icon: React.ReactNode; title: string; children: React.ReactNode; tone?: "teal" | "gold" | "orange" | "sky" }) {
  const c = { teal: "text-teal-300", gold: "text-gold-300", orange: "text-orange-300", sky: "text-sky-300" }[tone];
  return (
    <div>
      <div className={clsx("mb-2 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider", c)}>{icon}{title}</div>
      {children}
    </div>
  );
}

function AnswerCard({ a }: { a: LegalAnswer }) {
  const [showRefs, setShowRefs] = useState(true);
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="badge border-teal-400/30 bg-teal-400/10 text-teal-200"><Scale size={11} /> {a.topic_label}</span>
        {a.urgency === "high" && <span className="badge border-rose-400/40 bg-rose-500/15 text-rose-200"><ShieldAlert size={11} /> Urgent</span>}
        {a.consult_professional && <span className="badge border-amber-400/30 bg-amber-400/10 text-amber-200">Consult a qualified lawyer</span>}
        <ModeBadge mode={a.mode} />
      </div>
      <p className="text-[15px] leading-relaxed text-mist-100">{a.summary}</p>
      {a.user_stated_facts.length > 0 && (
        <div className="rounded-xl border border-white/[0.06] bg-ink-950/50 p-4">
          <Section icon={<UserIcon size={12} />} title="What you told us (your facts)" tone="sky"><List items={a.user_stated_facts} /></Section>
        </div>
      )}
      <div className="grid gap-5 md:grid-cols-2">
        <Section icon={<Lightbulb size={12} />} title="Possible rights (AI interpretation)"><List items={a.possible_rights} /></Section>
        <Section icon={<ListChecks size={12} />} title="General procedures"><List items={a.general_procedures} /></Section>
      </div>
      {a.general_information.length > 0 && <Section icon={<BookMarked size={12} />} title="General information"><List items={a.general_information} /></Section>}
      <Section icon={<ListChecks size={12} />} title="Suggested next steps" tone="gold"><List items={a.next_steps} ordered /></Section>

      <div className="rounded-xl border border-white/[0.06] bg-ink-950/40">
        <button className="flex w-full items-center justify-between px-4 py-3 text-left" onClick={() => setShowRefs((s) => !s)}>
          <span className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-gold-300"><BookMarked size={12} /> Legal references ({a.references.length})</span>
          <ChevronDown size={14} className={clsx("text-mist-500 transition", showRefs && "rotate-180")} />
        </button>
        {showRefs && (
          <div className="space-y-3 border-t border-white/[0.06] p-4">
            {a.references.length === 0 && <p className="text-sm text-mist-400">No sufficiently relevant passage was found in the verified knowledge base. The assistant does not cite laws it cannot verify.</p>}
            {a.references.map((r) => (
              <div key={r.chunk_id} className="rounded-lg border border-white/[0.06] bg-ink-900/60 p-3.5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="text-sm font-semibold text-white">{r.source_title}</div>
                  <VerifyBadge status={r.verification_status} />
                </div>
                <div className="mt-0.5 text-[11px] text-mist-500">{r.jurisdiction}{r.heading ? ` · ${r.heading}` : ""}{r.verified_at ? ` · checked ${r.verified_at}` : ""}</div>
                <p className="mt-2 border-l-2 border-gold-500/40 pl-3 text-xs leading-relaxed text-mist-300 rtl:border-l-0 rtl:border-r-2 rtl:pl-0 rtl:pr-3">{r.excerpt}</p>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                  <span className="text-mist-500">{r.relevance}</span>
                  {r.official_url && <a href={r.official_url} target="_blank" rel="noreferrer noopener" className="flex items-center gap-1 text-teal-300 hover:underline">Official source <ExternalLink size={11} /></a>}
                </div>
                {r.requires_verification && <p className="mt-2 text-[11px] text-orange-200">⚠ Requires verification against the official text by a qualified lawyer.</p>}
              </div>
            ))}
          </div>
        )}
      </div>

      {a.uncertainties.length > 0 && (
        <div className="rounded-xl border border-orange-400/25 bg-orange-500/[0.06] p-4">
          <Section icon={<AlertTriangle size={12} />} title="Uncertainties & limits" tone="orange"><List items={a.uncertainties} /></Section>
        </div>
      )}
      {a.follow_up_questions.length > 0 && (
        <Section icon={<HelpCircle size={12} />} title="Questions that would help clarify" tone="sky"><List items={a.follow_up_questions} /></Section>
      )}
      <p className="border-t border-white/[0.06] pt-3 text-[11px] leading-relaxed text-mist-500">{a.disclaimer}</p>
    </div>
  );
}

export default function Assistant() {
  const [sp, setSp] = useSearchParams();
  const { lang, t } = useI18n();
  const ensureConsent = useAiConsent();
  const toast = useToast();
  const [convs, setConvs] = useState<Conv[]>([]);
  const [active, setActive] = useState<number | null>(sp.get("c") ? Number(sp.get("c")) : null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [q, setQ] = useState("");
  const [answerLang, setAnswerLang] = useState<"en" | "ur">(lang);
  const [busy, setBusy] = useState(false);
  const [loadingConv, setLoadingConv] = useState(false);
  const [del, setDel] = useState<number | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  const loadConvs = () => api.get<Conv[]>("/api/assistant/conversations").then(setConvs).catch(() => {});
  useEffect(() => { loadConvs(); }, []);
  useEffect(() => setAnswerLang(lang), [lang]);
  useEffect(() => {
    if (!active) { setMessages([]); return; }
    setLoadingConv(true);
    api.get<{ messages: Message[] }>(`/api/assistant/conversations/${active}`).then((r) => setMessages(r.messages)).catch(() => setActive(null)).finally(() => setLoadingConv(false));
  }, [active]);
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, busy]);

  const ask = async (text?: string) => {
    const question = (text ?? q).trim();
    if (question.length < 3 || busy) return;
    if (!(await ensureConsent())) return;
    setBusy(true);
    setQ("");
    const temp: Message = { id: -Date.now(), role: "user", content: question, structured: null, mode: null, created_at: new Date().toISOString() };
    setMessages((m) => [...m, temp]);
    try {
      const r = await api.post<{ conversation_id: number; message: Message }>("/api/assistant/ask", { question, conversation_id: active, language: answerLang });
      setMessages((m) => [...m, r.message]);
      if (!active) { setActive(r.conversation_id); setSp({ c: String(r.conversation_id) }); }
      loadConvs();
    } catch (e) {
      setMessages((m) => m.filter((x) => x.id !== temp.id));
      setQ(question);
      toast("error", (e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const newChat = () => { setActive(null); setSp({}); setMessages([]); };

  return (
    <div className="grid h-[calc(100vh-8.5rem)] gap-5 lg:grid-cols-[280px_1fr]">
      <aside className="card hidden flex-col overflow-hidden lg:flex">
        <div className="border-b border-white/[0.06] p-3"><button className="btn-primary w-full" onClick={newChat}><MessageSquarePlus size={16} /> New conversation</button></div>
        <div className="flex-1 space-y-1 overflow-y-auto p-2">
          {convs.length === 0 && <p className="p-3 text-xs text-mist-500">Your conversations will appear here.</p>}
          {convs.map((c) => (
            <div key={c.id} className={clsx("group flex items-center gap-1 rounded-xl transition", active === c.id ? "bg-white/[0.06] ring-1 ring-inset ring-teal-400/20" : "hover:bg-white/[0.03]")}>
              <button className="min-w-0 flex-1 px-3 py-2.5 text-left" onClick={() => { setActive(c.id); setSp({ c: String(c.id) }); }}>
                <div className="truncate text-sm text-mist-100">{c.title}</div>
                <div className="text-[11px] text-mist-500">{timeAgo(c.updated_at)}</div>
              </button>
              <button className="mr-1 rounded-lg p-1.5 text-mist-500 opacity-0 transition hover:text-rose-300 group-hover:opacity-100" onClick={() => setDel(c.id)} aria-label="Delete"><Trash2 size={14} /></button>
            </div>
          ))}
        </div>
      </aside>

      <section className="card flex min-h-0 flex-col overflow-hidden">
        <div className="flex items-center justify-between gap-3 border-b border-white/[0.06] px-5 py-3.5">
          <div className="flex items-center gap-3">
            <div className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-teal-500/30 to-gold-500/20 ring-1 ring-white/10"><Bot size={18} className="text-teal-200" /></div>
            <div><div className="text-sm font-semibold text-white">{t("assistant")}</div><div className="text-[11px] text-mist-500">Pakistan · grounded in a verified knowledge base</div></div>
          </div>
          <div className="flex items-center gap-2">
            <button className="btn-ghost btn-sm lg:hidden" onClick={newChat}><MessageSquarePlus size={14} /></button>
            <div className="flex rounded-lg border border-white/10 p-0.5 text-xs">
              {(["en", "ur"] as const).map((l) => (
                <button key={l} onClick={() => setAnswerLang(l)} className={clsx("rounded-md px-2.5 py-1 transition", answerLang === l ? "bg-teal-500/20 text-teal-100" : "text-mist-400")}>{l === "en" ? "English" : "اردو"}</button>
              ))}
            </div>
          </div>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto px-4 py-6 sm:px-8">
          {loadingConv && <div className="grid place-items-center py-10 text-teal-300"><Spinner size={24} /></div>}
          {!loadingConv && messages.length === 0 && (
            <div className="mx-auto max-w-2xl py-8 text-center">
              <div className="mx-auto mb-5 grid h-16 w-16 place-items-center rounded-2xl bg-gradient-to-br from-teal-500/25 to-gold-500/15 ring-1 ring-white/10"><Scale className="text-gold-300" size={28} /></div>
              <h2 className="h-display text-2xl">How can I help you understand your rights?</h2>
              <p className="mx-auto mt-2 max-w-lg text-sm text-mist-400">Describe your situation in plain words. I'll identify the legal topic, explain general rights and procedures, and point to verified references — never invented ones.</p>
              <div className="mt-8 grid gap-2 text-left sm:grid-cols-2">
                {SUGGESTIONS.map((s) => (
                  <button key={s} onClick={() => ask(s)} className="card card-hover p-3.5 text-left text-sm text-mist-200" dir="auto">{s}</button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m) => (
            <motion.div key={m.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className={clsx("flex gap-3", m.role === "user" && "flex-row-reverse")}>
              <div className={clsx("grid h-8 w-8 shrink-0 place-items-center rounded-lg ring-1 ring-white/10", m.role === "user" ? "bg-teal-500/20 text-teal-200" : "bg-gold-500/15 text-gold-300")}>
                {m.role === "user" ? <UserIcon size={15} /> : <Bot size={15} />}
              </div>
              <div dir="auto" className={clsx("max-w-[min(820px,100%)] rounded-2xl px-5 py-4", m.role === "user" ? "rounded-tr-md bg-teal-500/[0.12] text-mist-100 ring-1 ring-teal-400/20" : "rounded-tl-md bg-ink-850/90 ring-1 ring-white/[0.06]")}>
                {m.structured ? <AnswerCard a={m.structured} /> : <p className="whitespace-pre-wrap text-sm leading-relaxed">{m.content}</p>}
              </div>
            </motion.div>
          ))}
          {busy && (
            <div className="flex gap-3"><div className="grid h-8 w-8 place-items-center rounded-lg bg-gold-500/15 text-gold-300 ring-1 ring-white/10"><Bot size={15} /></div>
              <div className="flex items-center gap-3 rounded-2xl rounded-tl-md bg-ink-850/90 px-5 py-4 text-sm text-mist-400 ring-1 ring-white/[0.06]">
                <span className="flex gap-1">{[0, 1, 2].map((i) => <motion.span key={i} className="h-1.5 w-1.5 rounded-full bg-teal-300" animate={{ opacity: [0.2, 1, 0.2] }} transition={{ repeat: Infinity, duration: 1.2, delay: i * 0.2 }} />)}</span>
                Searching the knowledge base and preparing a structured answer…
              </div></div>
          )}
          <div ref={bottom} />
        </div>

        <div className="border-t border-white/[0.06] p-4">
          <form onSubmit={(e) => { e.preventDefault(); ask(); }} className="flex items-end gap-2 rounded-2xl border border-white/10 bg-ink-950/60 p-2 focus-within:border-teal-400/50">
            <textarea dir="auto" rows={2} value={q} onChange={(e) => setQ(e.target.value)} maxLength={6000}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(); } }}
              placeholder={t("askPlaceholder")} className="max-h-40 min-h-[44px] flex-1 resize-none bg-transparent px-3 py-2 text-sm text-mist-100 placeholder:text-mist-500 focus:outline-none focus-visible:ring-0 focus-visible:ring-offset-0" />
            <button className="btn-primary h-11" disabled={busy || q.trim().length < 3}>{busy ? <Spinner /> : <Send size={16} />}<span className="hidden sm:inline">{t("send")}</span></button>
          </form>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <VoiceInput disabled={busy}
              onTranscript={(text) => setQ((prev) => (prev.trim() ? `${prev.trim()} ${text}` : text))} />
            <span className="text-[11px] text-mist-500">Voice is transcribed into the box above — review and edit it before sending. Replies are text only.</span>
          </div>
          <p className="mt-2 text-center text-[11px] text-mist-500">{t("notAdvice")} Need to act? <Link to="/app/complaints/new" className="link">Register a complaint</Link> or <Link to="/app/cases" className="link">prepare your case</Link>.</p>
        </div>
      </section>
      <Confirm open={del !== null} onClose={() => setDel(null)} title="Delete conversation?" danger confirmLabel="Delete"
        text="This permanently removes the conversation and its messages."
        onConfirm={async () => { await api.del(`/api/assistant/conversations/${del}`); if (active === del) newChat(); loadConvs(); toast("success", "Conversation deleted"); }} />
    </div>
  );
}
