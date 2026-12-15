import { motion } from "framer-motion";
import {
  ArrowRight, BadgeCheck, Bot, Briefcase, Building2, CalendarClock, FileSearch, GanttChart, Inbox, Lock, Scale, ShieldCheck, Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";
import { LangToggle, Logo } from "@/components/Layout";
import { useAuth, homeFor } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

const FEATURES = [
  { icon: <Bot />, title: "AI Legal Rights Assistant", text: "Describe your problem in English or Urdu. Get structured, plain-language information grounded in a verified Pakistani legal knowledge base." },
  { icon: <Inbox />, title: "Complaint registration", text: "Register and track complaints with a unique reference number, status workflow, document uploads and downloadable summaries." },
  { icon: <Building2 />, title: "Official portal directory", text: "Find the right government channel — Citizen Portal, Ombudsman, NCCIA, FOSPAH and more — with verification dates." },
  { icon: <Briefcase />, title: "Case preparation engine", text: "Turn your story into an organised workspace: issues, parties, dates, missing information and questions for your lawyer." },
  { icon: <FileSearch />, title: "Document intelligence", text: "Upload PDFs, Word files and photos. OCR, summaries, key dates, names and important clauses — clearly marked as unverified." },
  { icon: <GanttChart />, title: "Timeline & evidence", text: "Build a verified chronology, link evidence to events and export a consultation-ready briefing PDF." },
];

const STEPS = [
  ["Describe", "Tell JUSTICE AI what happened, in your own words."],
  ["Understand", "Learn the general legal topic, possible rights and procedures."],
  ["Organise", "Build your timeline, evidence and document inventory."],
  ["Prepare", "Walk into your lawyer's office with a professional briefing."],
];

export default function Landing() {
  const { user } = useAuth();
  const { t } = useI18n();
  return (
    <div className="relative min-h-screen overflow-hidden">
      <div className="pointer-events-none absolute inset-0 bg-grid-fade" />
      <div className="pointer-events-none absolute inset-0 opacity-[0.07]" style={{ backgroundImage: "linear-gradient(rgba(255,255,255,.4) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.4) 1px, transparent 1px)", backgroundSize: "64px 64px", maskImage: "radial-gradient(ellipse at top, black 30%, transparent 70%)" }} />

      <header className="relative z-10 mx-auto flex max-w-7xl items-center justify-between px-6 py-6">
        <Logo />
        <div className="flex items-center gap-3">
          <LangToggle />
          {user ? <Link to={homeFor(user.role)} className="btn-primary">Open dashboard <ArrowRight size={16} /></Link> : (
            <><Link to="/login" className="btn-ghost hidden sm:inline-flex">{t("signIn")}</Link><Link to="/register" className="btn-primary">{t("register")}</Link></>
          )}
        </div>
      </header>

      <section className="relative z-10 mx-auto max-w-7xl px-6 pb-20 pt-10 lg:pt-20">
        <div className="grid items-center gap-14 lg:grid-cols-[1.1fr_.9fr]">
          <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-gold-500/30 bg-gold-500/[0.07] px-3.5 py-1.5 text-xs text-gold-200">
              <Sparkles size={13} /> GenAI legal-information platform for Pakistan · English & اردو
            </div>
            <h1 className="h-display text-4xl leading-[1.08] sm:text-5xl lg:text-6xl">
              Understand your rights.<br /><span className="bg-gradient-to-r from-teal-300 via-teal-200 to-gold-300 bg-clip-text text-transparent">Organise your case.</span><br />Prepare for justice.
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-relaxed text-mist-300">
              JUSTICE AI helps you make sense of a legal problem, register and track complaints, organise evidence and prepare focused questions before you meet a qualified lawyer.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to={user ? homeFor(user.role) : "/register"} className="btn-primary px-6 py-3 text-base">Get started free <ArrowRight size={18} /></Link>
              <Link to="/login" className="btn-ghost px-6 py-3 text-base">Try the demo accounts</Link>
            </div>
            <div className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-xs text-mist-400">
              <span className="flex items-center gap-1.5"><ShieldCheck size={14} className="text-teal-300" /> Role-based access & audit logs</span>
              <span className="flex items-center gap-1.5"><BadgeCheck size={14} className="text-teal-300" /> No invented legal citations</span>
              <span className="flex items-center gap-1.5"><Lock size={14} className="text-teal-300" /> Private document storage</span>
            </div>
          </motion.div>

          <motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.7, delay: 0.15 }} className="relative">
            <div className="absolute -inset-6 rounded-[32px] bg-gradient-to-br from-teal-500/20 via-transparent to-gold-500/15 blur-2xl" />
            <div className="card relative overflow-hidden p-0">
              <div className="flex items-center gap-2 border-b border-white/[0.06] px-5 py-3.5">
                <div className="flex gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-rose-400/70" /><span className="h-2.5 w-2.5 rounded-full bg-gold-400/70" /><span className="h-2.5 w-2.5 rounded-full bg-teal-400/70" /></div>
                <span className="ml-2 text-xs text-mist-500">AI Legal Assistant</span>
              </div>
              <div className="space-y-4 p-5">
                <div className="ml-auto max-w-[85%] rounded-2xl rounded-tr-md bg-teal-500/15 px-4 py-3 text-sm text-mist-100 ring-1 ring-teal-400/20">
                  My employer hasn't paid my salary for three months and now says I'll be let go. What can I do?
                </div>
                <div className="max-w-[92%] space-y-3 rounded-2xl rounded-tl-md bg-ink-850 px-4 py-4 text-sm ring-1 ring-white/[0.06]">
                  <div className="flex items-center gap-2"><span className="badge border-teal-400/30 bg-teal-400/10 text-teal-200">Employment & workplace</span><span className="badge border-amber-400/30 bg-amber-400/10 text-amber-200">Consult a lawyer</span></div>
                  <p className="text-mist-200">Workers generally have a right to receive agreed wages on time. Termination may need to follow the notice and procedure in the applicable labour law and your contract.</p>
                  <div className="rounded-xl border border-white/[0.06] bg-ink-950/60 p-3">
                    <div className="text-[11px] uppercase tracking-wider text-mist-500">Reference · requires verification</div>
                    <div className="mt-1 text-xs text-gold-200">Payment of Wages Act, 1936 — scope note</div>
                  </div>
                  <div className="text-[11px] text-mist-500">General legal information only — not legal advice.</div>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      <section className="relative z-10 mx-auto max-w-7xl px-6 pb-20">
        <div className="mb-10 text-center">
          <div className="text-[11px] font-semibold uppercase tracking-[0.22em] text-gold-400">One platform</div>
          <h2 className="h-display mt-2 text-3xl">Everything you need before you see a lawyer</h2>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f, i) => (
            <motion.div key={f.title} initial={{ opacity: 0, y: 14 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.05 }} className="card card-pad card-hover">
              <div className="mb-4 inline-grid h-11 w-11 place-items-center rounded-xl bg-gradient-to-br from-teal-500/20 to-gold-500/10 text-teal-300 ring-1 ring-white/10">{f.icon}</div>
              <h3 className="font-display text-lg font-semibold text-white">{f.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-mist-400">{f.text}</p>
            </motion.div>
          ))}
        </div>
      </section>

      <section className="relative z-10 mx-auto max-w-7xl px-6 pb-20">
        <div className="card grid gap-8 p-8 lg:grid-cols-4 lg:p-10">
          {STEPS.map(([title, text], i) => (
            <div key={title}>
              <div className="font-display text-4xl font-semibold text-gold-400/80">0{i + 1}</div>
              <div className="mt-2 font-semibold text-white">{title}</div>
              <p className="mt-1 text-sm text-mist-400">{text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="relative z-10 mx-auto max-w-7xl px-6 pb-24">
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="card card-pad">
            <Scale className="text-gold-400" />
            <h3 className="h-display mt-4 text-2xl">Built for honesty, not hype</h3>
            <ul className="mt-4 space-y-3 text-sm text-mist-300">
              <li className="flex gap-2"><BadgeCheck size={16} className="mt-0.5 shrink-0 text-teal-300" /> The AI may only cite passages that exist in the curated knowledge base. Anything else is removed and flagged.</li>
              <li className="flex gap-2"><BadgeCheck size={16} className="mt-0.5 shrink-0 text-teal-300" /> Every reference shows its verification status and date.</li>
              <li className="flex gap-2"><BadgeCheck size={16} className="mt-0.5 shrink-0 text-teal-300" /> Complaints registered here are never presented as filed with a government body.</li>
              <li className="flex gap-2"><BadgeCheck size={16} className="mt-0.5 shrink-0 text-teal-300" /> Without an API key the app runs in a clearly labelled demo mode.</li>
            </ul>
          </div>
          <div className="card card-pad">
            <CalendarClock className="text-teal-300" />
            <h3 className="h-display mt-4 text-2xl">Four roles, one secure workflow</h3>
            <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
              {[["Citizens", "Ask, complain, prepare"], ["Complaint officers", "Review assigned complaints"], ["Legal professionals", "Review shared cases"], ["Administrators", "Govern, assign, audit"]].map(([a, b]) => (
                <div key={a} className="rounded-xl border border-white/[0.06] bg-ink-950/40 p-3.5"><div className="font-semibold text-white">{a}</div><div className="text-xs text-mist-400">{b}</div></div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <footer className="relative z-10 border-t border-white/[0.06] py-8">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-3 px-6 text-xs text-mist-500 sm:flex-row">
          <span>© {new Date().getFullYear()} JUSTICE AI · {t("tagline")}</span>
          <span>JUSTICE AI provides general legal information and is not a law firm. It does not provide legal representation.</span>
        </div>
      </footer>
    </div>
  );
}
