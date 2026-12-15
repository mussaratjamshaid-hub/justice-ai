import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Lang = "en" | "ur";

const DICT = {
  en: {
    tagline: "Understand Your Rights. Organize Your Case. Prepare for Justice.",
    dashboard: "Dashboard", assistant: "AI Legal Assistant", complaints: "Complaints", newComplaint: "New complaint", directory: "Official portals",
    cases: "Case preparation", documents: "Documents", drafts: "Document drafts", analytics: "Analytics", consultations: "Consultations", notifications: "Notifications", profile: "Profile & privacy",
    queue: "My queue", overview: "Overview", users: "Users", professionals: "Professionals", audit: "Audit logs", knowledge: "Legal knowledge",
    aiUsage: "AI monitoring", allComplaints: "All complaints", sharedCases: "Shared cases", signOut: "Sign out", signIn: "Sign in", register: "Create account",
    askPlaceholder: "Describe your legal problem in your own words…", send: "Ask", workspace: "Workspace",
    notAdvice: "General legal information only — not legal advice. Verify with a qualified lawyer.",
  },
  ur: {
    tagline: "اپنے حقوق جانیں۔ اپنا مقدمہ منظم کریں۔ انصاف کے لیے تیاری کریں۔",
    dashboard: "ڈیش بورڈ", assistant: "اے آئی قانونی معاون", complaints: "شکایات", newComplaint: "نئی شکایت", directory: "سرکاری پورٹلز",
    cases: "مقدمے کی تیاری", documents: "دستاویزات", drafts: "دستاویزی مسودے", analytics: "تجزیات", consultations: "مشاورت", notifications: "اطلاعات", profile: "پروفائل و رازداری",
    queue: "میری قطار", overview: "جائزہ", users: "صارفین", professionals: "وکلاء", audit: "آڈٹ لاگز", knowledge: "قانونی معلومات",
    aiUsage: "اے آئی نگرانی", allComplaints: "تمام شکایات", sharedCases: "شیئر شدہ مقدمات", signOut: "سائن آؤٹ", signIn: "سائن ان", register: "اکاؤنٹ بنائیں",
    askPlaceholder: "اپنا قانونی مسئلہ اپنے الفاظ میں بیان کریں…", send: "پوچھیں", workspace: "ورک اسپیس",
    notAdvice: "صرف عمومی قانونی معلومات — قانونی مشورہ نہیں۔ کسی مستند وکیل سے تصدیق کریں۔",
  },
} as const;

export type Key = keyof (typeof DICT)["en"];

const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: (k: Key) => string }>({
  lang: "en", setLang: () => {}, t: (k) => DICT.en[k],
});

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem("jai_lang") as Lang) || "en");
  useEffect(() => {
    localStorage.setItem("jai_lang", lang);
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ur" ? "rtl" : "ltr";
  }, [lang]);
  return <Ctx.Provider value={{ lang, setLang, t: (k) => DICT[lang][k] ?? DICT.en[k] }}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);
