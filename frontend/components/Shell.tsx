"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { BookOpen, Captions, Clapperboard, Cpu, Download, FolderOpen, Home, KeyRound, Menu, PanelLeftClose, PlusCircle, Scissors, Settings, Sparkles, Youtube } from "lucide-react";
import { ToastProvider } from "./ui";

const NAV = [
  ["/", "Dashboard", Home], ["/new", "New Project", PlusCircle], ["/youtube", "YouTube Import", Youtube],
  ["/clips", "AI Clip Finder", Sparkles], ["/editor", "Video Editor", Scissors], ["/projects", "My Projects", FolderOpen],
  ["/models", "AI Models", Cpu], ["/api-manager", "API Manager", KeyRound], ["/captions", "Caption Studio", Captions],
  ["/export", "Export Center", Download], ["/settings", "Settings", Settings], ["/docs", "Documentation", BookOpen],
] as const;

function Inner({ children }: { children: ReactNode }) {
  const path = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [path]);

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
          <button className="flex-1 bg-black/60" onClick={() => setOpen(false)} aria-label="Close menu" />
        </div>
      )}
      <div className="flex-1 min-w-0">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-bg/90 backdrop-blur px-4 h-14">
          <button className="md:hidden btn-ghost !p-2" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={18} /></button>
          <button className="hidden md:inline-flex btn-ghost !p-2" onClick={() => setCollapsed(!collapsed)} aria-label="Collapse sidebar"><PanelLeftClose size={18} /></button>
          <div className="flex-1" />
          <Link href="/new" className="btn-primary"><PlusCircle size={16} />New project</Link>
          <span className="text-xs text-muted hidden sm:inline">Personal workspace</span>
        </header>
        <main className="p-4 sm:p-6 max-w-6xl mx-auto">{children}</main>
      </div>
    </div>
  );
}

export default function Shell({ children }: { children: ReactNode }) {
  return <ToastProvider><Inner>{children}</Inner></ToastProvider>;
}
