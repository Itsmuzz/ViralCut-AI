"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { BookOpen, Captions, Clapperboard, Cpu, Download, FolderOpen, Home, KeyRound, Menu, PanelLeftClose, PlusCircle, Scissors, Settings, Sparkles, Youtube } from "lucide-react";
import { devLogin, getToken, setToken } from "@/lib/api";
import { ToastProvider, useToast } from "./ui";

const NAV = [
  ["/", "Dashboard", Home], ["/new", "New Project", PlusCircle], ["/youtube", "YouTube Import", Youtube],
  ["/clips", "AI Clip Finder", Sparkles], ["/editor", "Video Editor", Scissors], ["/projects", "My Projects", FolderOpen],
  ["/models", "AI Models", Cpu], ["/api-manager", "API Manager", KeyRound], ["/captions", "Caption Studio", Captions],
  ["/export", "Export Center", Download], ["/settings", "Settings", Settings], ["/docs", "Documentation", BookOpen],
] as const;

function Login({ onDone }: { onDone: () => void }) {
  const [name, setName] = useState("");
  const toast = useToast();
  const production = process.env.NODE_ENV === "production";
  return (
    <div className="min-h-screen grid place-items-center p-4">
      <form className="card w-full max-w-sm space-y-3" onSubmit={async (e) => {
        e.preventDefault();
        try { await devLogin(name.trim()); onDone(); } catch (err: any) { toast("err", err.message); }
      }}>
        <div className="flex items-center gap-2 text-lg font-semibold"><Clapperboard className="text-brand" /> ViralCut AI</div>
        {production ? (
          <p className="text-sm text-amber-300">Production sign-in is not configured yet. Supabase Auth integration is required before using this deployment.</p>
        ) : (
          <>
            <p className="text-sm text-muted">Development sign-in. This is available only when running locally.</p>
            <input className="input" placeholder="Username (letters, digits, . _ -)" value={name} onChange={(e) => setName(e.target.value)} pattern="[\w.\-]+" required />
          </>
        )}
        <button className="btn-primary w-full" disabled={production || !name.trim()}>{production ? "Production auth not configured" : "Continue"}</button>
      </form>
    </div>
  );
}

function Inner({ children }: { children: ReactNode }) {
  const path = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [open, setOpen] = useState(false);
  const [authed, setAuthed] = useState<boolean | null>(null);
  useEffect(() => setAuthed(!!getToken()), []);
  useEffect(() => setOpen(false), [path]);
  if (authed === null) return null;
  if (!authed) return <Login onDone={() => setAuthed(true)} />;

  const sidebar = (
    <nav className="flex flex-col gap-1 p-3">
      <div className="flex items-center gap-2 px-2 py-3 font-semibold"><Clapperboard className="text-brand shrink-0" />{!collapsed && "ViralCut AI"}</div>
      {NAV.map(([href, label, Icon]) => {
        const active = href === "/" ? path === "/" : path.startsWith(href);
        return (
          <Link key={href} href={href} title={label}
            className={`flex items-center gap-3 rounded-xl px-3 py-2 text-sm transition ${active ? "bg-brand/15 text-white border border-brand/40" : "text-muted hover:bg-white/5 border border-transparent"}`}>
            <Icon size={18} className="shrink-0" />{!collapsed && label}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen flex">
      <aside className={`hidden md:block border-r border-line bg-card/40 shrink-0 transition-all ${collapsed ? "w-16" : "w-60"}`}>{sidebar}</aside>
      {open && (
        <div className="md:hidden fixed inset-0 z-40 flex">
          <div className="w-64 bg-card border-r border-line overflow-y-auto">{sidebar}</div>
          <div className="flex-1 bg-black/60" onClick={() => setOpen(false)} />
        </div>
      )}
      <div className="flex-1 min-w-0">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-bg/90 backdrop-blur px-4 h-14">
          <button className="md:hidden btn-ghost !p-2" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={18} /></button>
          <button className="hidden md:inline-flex btn-ghost !p-2" onClick={() => setCollapsed(!collapsed)} aria-label="Collapse sidebar"><PanelLeftClose size={18} /></button>
          <div className="flex-1" />
          <Link href="/new" className="btn-primary"><PlusCircle size={16} />New project</Link>
          <button className="btn-ghost" onClick={() => { setToken(null); setAuthed(false); }}>Sign out</button>
        </header>
        <main className="p-4 sm:p-6 max-w-6xl mx-auto">{children}</main>
      </div>
    </div>
  );
}

export default function Shell({ children }: { children: ReactNode }) {
  return <ToastProvider><Inner>{children}</Inner></ToastProvider>;
}
