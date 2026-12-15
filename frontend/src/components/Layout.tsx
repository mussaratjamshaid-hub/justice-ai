import clsx from "clsx";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity, BarChart3, Bell, BookOpen, Bot, Briefcase, Building2, CalendarClock, ChevronDown, FileStack, FileText, Gauge, Inbox, Languages,
  LogOut, Menu, Scale, ScrollText, ShieldCheck, UserCog, Users, X, Library,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { timeAgo } from "@/lib/format";
import { useI18n, type Key } from "@/lib/i18n";
import type { Notification } from "@/lib/types";
import { ModeBadge, useToast } from "./ui";

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link to="/" className="flex items-center gap-2.5">
      <div className="relative grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-ink-700 to-ink-900 ring-1 ring-gold-500/40">
        <Scale size={18} className="text-gold-400" />
        <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full bg-teal-400 ring-2 ring-ink-950" />
      </div>
      {!compact && (
        <div className="leading-none">
          <div className="font-display text-[17px] font-semibold tracking-wide text-white">JUSTICE <span className="text-teal-300">AI</span></div>
          <div className="mt-1 text-[9.5px] uppercase tracking-[0.22em] text-mist-500">Legal rights platform</div>
        </div>
      )}
    </Link>
  );
}

type Item = { to: string; key: Key; icon: ReactNode; end?: boolean };
const NAV: Record<string, Item[]> = {
  citizen: [
    { to: "/app", key: "dashboard", icon: <Gauge size={18} />, end: true },
    { to: "/app/assistant", key: "assistant", icon: <Bot size={18} /> },
    { to: "/app/complaints", key: "complaints", icon: <Inbox size={18} /> },
    { to: "/app/cases", key: "cases", icon: <Briefcase size={18} /> },
    { to: "/app/documents", key: "documents", icon: <FileStack size={18} /> },
    { to: "/app/drafts", key: "drafts", icon: <FileText size={18} /> },
    { to: "/app/analytics", key: "analytics", icon: <BarChart3 size={18} /> },
    { to: "/app/consultations", key: "consultations", icon: <CalendarClock size={18} /> },
    { to: "/app/directory", key: "directory", icon: <Building2 size={18} /> },
  ],
  legal_professional: [
    { to: "/app/professional", key: "dashboard", icon: <Gauge size={18} />, end: true },
    { to: "/app/assistant", key: "assistant", icon: <Bot size={18} /> },
    { to: "/app/cases", key: "cases", icon: <Briefcase size={18} /> },
    { to: "/app/documents", key: "documents", icon: <FileStack size={18} /> },
    { to: "/app/drafts", key: "drafts", icon: <FileText size={18} /> },
    { to: "/app/analytics", key: "analytics", icon: <BarChart3 size={18} /> },
    { to: "/app/directory", key: "directory", icon: <Building2 size={18} /> },
  ],
  complaint_officer: [
    { to: "/app/officer", key: "queue", icon: <Inbox size={18} />, end: true },
    { to: "/app/directory", key: "directory", icon: <Building2 size={18} /> },
  ],
  administrator: [
    { to: "/app/admin", key: "overview", icon: <Gauge size={18} />, end: true },
    { to: "/app/admin/complaints", key: "allComplaints", icon: <Inbox size={18} /> },
    { to: "/app/admin/users", key: "users", icon: <Users size={18} /> },
    { to: "/app/admin/professionals", key: "professionals", icon: <ShieldCheck size={18} /> },
    { to: "/app/admin/knowledge", key: "knowledge", icon: <Library size={18} /> },
    { to: "/app/admin/ai", key: "aiUsage", icon: <Activity size={18} /> },
    { to: "/app/admin/audit", key: "audit", icon: <ScrollText size={18} /> },
    { to: "/app/analytics", key: "analytics", icon: <BarChart3 size={18} /> },
    { to: "/app/directory", key: "directory", icon: <Building2 size={18} /> },
  ],
};

const ROLE_LABEL: Record<string, string> = {
  citizen: "Citizen", legal_professional: "Legal professional", complaint_officer: "Complaint officer", administrator: "Administrator",
};

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { user } = useAuth();
  const { t } = useI18n();
  const [mode, setMode] = useState<string | null>(null);
  useEffect(() => { api.get<{ mode: string }>("/api/assistant/status").then((r) => setMode(r.mode)).catch(() => {}); }, []);
  const items = NAV[user?.role ?? "citizen"];
  return (
    <div className="flex h-full flex-col">
      <div className="px-5 pb-6 pt-5"><Logo /></div>
      <div className="px-3 text-[10px] font-semibold uppercase tracking-[0.2em] text-mist-500">{ROLE_LABEL[user?.role ?? "citizen"]} {t("workspace")}</div>
      <nav className="mt-2 flex-1 space-y-1 px-3">
        {items.map((it) => (
          <NavLink key={it.to} to={it.to} end={it.end} onClick={onNavigate} className={({ isActive }) => clsx("nav-item", isActive && "active")}>
            {it.icon}<span>{t(it.key)}</span>
          </NavLink>
        ))}
        <div className="my-3 divider" />
        <NavLink to="/app/notifications" onClick={onNavigate} className={({ isActive }) => clsx("nav-item", isActive && "active")}><Bell size={18} />{t("notifications")}</NavLink>
        <NavLink to="/app/profile" onClick={onNavigate} className={({ isActive }) => clsx("nav-item", isActive && "active")}><UserCog size={18} />{t("profile")}</NavLink>
      </nav>
      <div className="m-3 rounded-xl border border-white/[0.06] bg-ink-950/50 p-3.5">
        <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-mist-500">AI engine</div>
        <ModeBadge mode={mode} />
        <p className="mt-2 text-[11px] leading-relaxed text-mist-500">{t("notAdvice")}</p>
      </div>
    </div>
  );
}

function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<{ unread: number; items: Notification[] }>({ unread: 0, items: [] });
  const nav = useNavigate();
  const ref = useRef<HTMLDivElement>(null);
  const load = () => api.get<typeof data>("/api/notifications?limit=8").then(setData).catch(() => {});
  useEffect(() => {
    load();
    const id = setInterval(load, 30000);
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => { clearInterval(id); document.removeEventListener("mousedown", close); };
  }, []);
  const openItem = async (n: Notification) => {
    if (!n.read) await api.post(`/api/notifications/${n.id}/read`).catch(() => {});
    setOpen(false);
    load();
    if (n.link) nav(n.link);
  };
  return (
    <div className="relative" ref={ref}>
      <button className="relative rounded-xl p-2.5 text-mist-300 transition hover:bg-white/5 hover:text-white" onClick={() => setOpen((o) => !o)} aria-label="Notifications">
        <Bell size={19} />
        {data.unread > 0 && <span className="absolute right-1.5 top-1.5 grid h-4 min-w-4 place-items-center rounded-full bg-gold-500 px-1 text-[9px] font-bold text-ink-950">{data.unread > 9 ? "9+" : data.unread}</span>}
      </button>
      <AnimatePresence>
        {open && (
          <motion.div initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }}
            className="card absolute right-0 z-40 mt-2 w-[min(380px,90vw)] overflow-hidden rtl:left-0 rtl:right-auto">
            <div className="flex items-center justify-between border-b border-white/[0.06] px-4 py-3">
              <span className="text-sm font-semibold text-white">Notifications</span>
              <button className="text-xs text-teal-300 hover:underline" onClick={async () => { await api.post("/api/notifications/read-all"); load(); }}>Mark all read</button>
            </div>
            <div className="max-h-96 overflow-y-auto">
              {data.items.length === 0 && <div className="px-4 py-8 text-center text-sm text-mist-500">You're all caught up.</div>}
              {data.items.map((n) => (
                <button key={n.id} onClick={() => openItem(n)} className="flex w-full gap-3 border-b border-white/[0.04] px-4 py-3 text-left transition hover:bg-white/[0.03]">
                  <span className={clsx("mt-1.5 h-2 w-2 shrink-0 rounded-full", n.read ? "bg-transparent" : "bg-teal-400")} />
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium text-mist-100">{n.title}</span>
                    <span className="line-clamp-2 block text-xs text-mist-400">{n.body}</span>
                    <span className="mt-1 block text-[11px] text-mist-500">{timeAgo(n.created_at)}</span>
                  </span>
                </button>
              ))}
            </div>
            <Link to="/app/notifications" onClick={() => setOpen(false)} className="block border-t border-white/[0.06] px-4 py-2.5 text-center text-xs text-teal-300 hover:bg-white/[0.03]">View all</Link>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const nav = useNavigate();
  const initials = (user?.full_name ?? "?").split(" ").map((x) => x[0]).slice(0, 2).join("");
  return (
    <div className="relative">
      <button className="flex items-center gap-2.5 rounded-xl py-1.5 pl-1.5 pr-2.5 transition hover:bg-white/5" onClick={() => setOpen((o) => !o)} onBlur={() => setTimeout(() => setOpen(false), 150)}>
        <span className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-teal-500/30 to-gold-500/20 text-xs font-bold text-white ring-1 ring-white/10">{initials}</span>
        <span className="hidden text-left leading-tight md:block">
          <span className="block max-w-[160px] truncate text-sm font-medium text-white">{user?.full_name}</span>
          <span className="block text-[11px] text-mist-500">{ROLE_LABEL[user?.role ?? ""]}</span>
        </span>
        <ChevronDown size={14} className="text-mist-500" />
      </button>
      {open && (
        <div className="card absolute right-0 z-40 mt-2 w-52 overflow-hidden py-1 rtl:left-0 rtl:right-auto">
          <button className="flex w-full items-center gap-2 px-4 py-2.5 text-sm text-mist-200 hover:bg-white/5" onMouseDown={() => nav("/app/profile")}><UserCog size={15} /> {t("profile")}</button>
          <button className="flex w-full items-center gap-2 px-4 py-2.5 text-sm text-rose-200 hover:bg-white/5" onMouseDown={() => { logout(); nav("/login"); }}><LogOut size={15} /> {t("signOut")}</button>
        </div>
      )}
    </div>
  );
}

export function LangToggle() {
  const { lang, setLang } = useI18n();
  return (
    <button className="flex items-center gap-1.5 rounded-xl border border-white/10 px-2.5 py-1.5 text-xs text-mist-200 transition hover:bg-white/5"
      onClick={() => setLang(lang === "en" ? "ur" : "en")} title="Switch language / زبان تبدیل کریں">
      <Languages size={14} /> {lang === "en" ? "اردو" : "English"}
    </button>
  );
}

export default function AppLayout() {
  const { user, refresh } = useAuth();
  const toast = useToast();
  const [mobile, setMobile] = useState(false);
  const loc = useLocation();
  useEffect(() => setMobile(false), [loc.pathname]);
  const resend = async () => {
    try {
      const r = await api.post<{ message: string; dev_link?: string }>("/api/auth/resend-verification");
      toast("success", r.message);
      if (r.dev_link) window.location.href = r.dev_link;
    } catch (e) { toast("error", (e as Error).message); }
  };
  return (
    <div className="flex min-h-full">
      <aside className="no-print sticky top-0 hidden h-screen w-[264px] shrink-0 border-r border-white/[0.06] bg-ink-950/80 backdrop-blur lg:block rtl:border-l rtl:border-r-0">
        <Sidebar />
      </aside>
      <AnimatePresence>
        {mobile && (
          <motion.div className="fixed inset-0 z-50 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="absolute inset-0 bg-black/60" onClick={() => setMobile(false)} />
            <motion.aside initial={{ x: -280 }} animate={{ x: 0 }} exit={{ x: -280 }} transition={{ type: "spring", damping: 26 }}
              className="relative h-full w-[272px] border-r border-white/[0.06] bg-ink-950">
              <button className="absolute right-3 top-5 p-1.5 text-mist-400" onClick={() => setMobile(false)}><X size={18} /></button>
              <Sidebar onNavigate={() => setMobile(false)} />
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-white/[0.06] bg-ink-950/70 px-4 backdrop-blur-xl sm:px-6">
          <div className="flex items-center gap-3">
            <button className="rounded-lg p-2 text-mist-300 hover:bg-white/5 lg:hidden" onClick={() => setMobile(true)} aria-label="Menu"><Menu size={20} /></button>
            <div className="lg:hidden"><Logo compact /></div>
            <div className="hidden items-center gap-2 text-xs text-mist-500 sm:flex"><BookOpen size={14} className="text-gold-400" /> Pakistan · General legal information platform</div>
          </div>
          <div className="flex items-center gap-1.5 sm:gap-2">
            <LangToggle />
            <NotificationBell />
            <UserMenu />
          </div>
        </header>
        {user && !user.email_verified && (
          <div className="no-print flex flex-wrap items-center justify-between gap-2 border-b border-gold-500/20 bg-gold-500/[0.07] px-6 py-2.5 text-sm text-gold-100">
            <span className="flex items-center gap-2"><FileText size={15} /> Verify your email address to submit complaints.</span>
            <span className="flex gap-2"><button className="btn-gold btn-sm" onClick={resend}>Resend verification</button><button className="btn-ghost btn-sm" onClick={refresh}>I've verified</button></span>
          </div>
        )}
        {user?.is_demo && (
          <div className="no-print border-b border-white/[0.04] bg-ink-900/60 px-6 py-1.5 text-center text-[11px] text-mist-500">
            You are signed in with a <span className="text-gold-300">demo account</span>. Sample records are labelled “Demo data”.
          </div>
        )}
        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <motion.div key={loc.pathname} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  );
}
