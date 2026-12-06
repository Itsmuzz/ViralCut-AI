"use client";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { api } from "@/lib/api";

// ---------- toasts ----------
type Toast = { id: number; kind: "ok" | "err"; text: string };
const ToastCtx = createContext<(kind: "ok" | "err", text: string) => void>(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const push = useCallback((kind: "ok" | "err", text: string) => {
    const id = Date.now() + Math.random();
    setItems((x) => [...x, { id, kind, text }]);
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), 4500);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-[90vw]">
        {items.map((t) => (
          <div key={t.id} className="card !p-3 flex items-center gap-2 text-sm shadow-xl">
            {t.kind === "ok" ? <CheckCircle2 size={16} className="text-green-400" /> : <AlertCircle size={16} className="text-red-400" />}
            {t.text}
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export const Spinner = ({ label }: { label?: string }) => (
  <span className="inline-flex items-center gap-2 text-muted text-sm"><Loader2 size={16} className="animate-spin" />{label}</span>
);

export const Empty = ({ icon, title, hint }: { icon: ReactNode; title: string; hint?: string }) => (
  <div className="card text-center py-10 text-muted">
    <div className="mx-auto mb-3 w-fit opacity-60">{icon}</div>
    <div className="text-gray-200 font-medium">{title}</div>
    {hint && <div className="text-sm mt-1">{hint}</div>}
  </div>
);

export const PageTitle = ({ title, sub }: { title: string; sub?: string }) => (
  <div className="mb-5"><h1 className="text-xl sm:text-2xl font-semibold">{title}</h1>{sub && <p className="text-sm text-muted mt-1">{sub}</p>}</div>
);

// ---------- selected project (shared across pages via sessionStorage) ----------
export function useProjectId() {
  const [id, setId] = useState<string | null>(null);
  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get("project");
    const v = q || sessionStorage.getItem("vc_project");
    if (v) { setId(v); sessionStorage.setItem("vc_project", v); }
  }, []);
  return [id, (v: string) => { sessionStorage.setItem("vc_project", v); setId(v); }] as const;
}

export function useProject() {
  const [id, setId] = useProjectId();
  const [project, setProject] = useState<any>(null);
  const [error, setError] = useState("");
  const reload = useCallback(async () => {
    if (!id) return;
    try { setProject(await api(`/api/projects/${id}`)); setError(""); }
    catch (e: any) { setError(e.message); }
  }, [id]);
  useEffect(() => { reload(); }, [reload]);
  return { id, setId, project, reload, error };
}

export const NeedProject = () => (
  <Empty icon={<AlertCircle />} title="No project selected" hint="Open a project from My Projects or create a new one." />
);
