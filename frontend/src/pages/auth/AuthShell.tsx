import { motion } from "framer-motion";
import { Quote } from "lucide-react";
import type { ReactNode } from "react";
import { LangToggle, Logo } from "@/components/Layout";

export default function AuthShell({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_minmax(0,560px)]">
      <div className="relative hidden overflow-hidden border-r border-white/[0.06] lg:block">
        <div className="absolute inset-0 bg-grid-fade" />
        <div className="relative flex h-full flex-col justify-between p-12">
          <Logo />
          <div className="max-w-lg">
            <Quote className="text-gold-400" size={32} />
            <p className="h-display mt-4 text-3xl leading-snug">Justice begins with understanding. Walk into every consultation organised, informed and prepared.</p>
            <div className="gold-line mt-8 w-40" />
            <p className="mt-4 text-sm text-mist-400">General legal information for Pakistan · English & اردو</p>
          </div>
          <div className="grid grid-cols-3 gap-3 text-xs">
            {[["8", "Complaint categories"], ["7+", "Verified official channels"], ["4", "Secure user roles"]].map(([n, l]) => (
              <div key={l} className="card p-4"><div className="font-display text-2xl text-white">{n}</div><div className="text-mist-500">{l}</div></div>
            ))}
          </div>
        </div>
      </div>
      <div className="flex flex-col px-6 py-8 sm:px-12">
        <div className="flex items-center justify-between lg:justify-end"><div className="lg:hidden"><Logo /></div><LangToggle /></div>
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="mx-auto my-auto w-full max-w-md py-10">
          <h1 className="h-display text-3xl">{title}</h1>
          {subtitle && <p className="mt-2 text-sm text-mist-400">{subtitle}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-6 text-center text-sm text-mist-400">{footer}</div>}
        </motion.div>
      </div>
    </div>
  );
}
