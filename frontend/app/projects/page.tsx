"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Copy, FolderOpen, Pencil, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { Empty, PageTitle, Spinner, useToast } from "@/components/ui";

export default function Projects() {
  const toast = useToast();
  const [items, setItems] = useState<any[] | null>(null);
  const load = () => api("/api/projects").then(setItems).catch((e) => toast("err", e.message));
  useEffect(() => { load(); }, []); // eslint-disable-line
  const act = async (fn: () => Promise<any>, msg: string) => { try { await fn(); toast("ok", msg); load(); } catch (e: any) { toast("err", e.message); } };
  if (!items) return <Spinner label="Loading…" />;
  return (
    <>
      <PageTitle title="My projects" />
      {items.length === 0 ? <Empty icon={<FolderOpen />} title="No projects yet" hint="Create your first project from New Project." /> :
        <div className="grid gap-3">
          {items.map((p) => (
            <div key={p.id} className="card flex flex-wrap items-center gap-3 justify-between">
              <div className="min-w-0">
                <div className="font-medium truncate">{p.name}</div>
                <div className="text-xs text-muted">{new Date(p.created_at).toLocaleString()} · {p.clips?.length || 0} clips · <span className="badge">{p.status}</span></div>
              </div>
              <div className="flex gap-2">
                <Link href={`/clips?project=${p.id}`} className="btn-primary">Open</Link>
                <button className="btn-ghost" title="Rename" onClick={() => { const n = prompt("New name", p.name); if (n) act(() => api(`/api/projects/${p.id}`, { method: "PATCH", json: { name: n } }), "Renamed"); }}><Pencil size={16} /></button>
                <button className="btn-ghost" title="Duplicate" onClick={() => act(() => api(`/api/projects/${p.id}/duplicate`, { method: "POST" }), "Duplicated")}><Copy size={16} /></button>
                <button className="btn-danger" title="Delete" onClick={() => confirm(`Delete “${p.name}”?`) && act(() => api(`/api/projects/${p.id}`, { method: "DELETE" }), "Deleted")}><Trash2 size={16} /></button>
              </div>
            </div>))}
        </div>}
    </>
  );
}
