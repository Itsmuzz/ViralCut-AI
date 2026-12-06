"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Film, FolderOpen, KeyRound, PlusCircle, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { Empty, PageTitle, Spinner } from "@/components/ui";

export default function Dashboard() {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    Promise.all([api("/api/projects"), api("/api/exports"), api("/api/providers"), api("/api/health")])
      .then(([projects, exports, prov, health]) => setD({ projects, exports, prov: prov.items, health }))
      .catch((e) => setErr(e.message));
  }, []);
  if (err) return <div className="card text-red-300">{err}</div>;
  if (!d) return <Spinner label="Loading…" />;
  const clips = d.projects.reduce((n: number, p: any) => n + (p.clips?.length || 0), 0);
  const done = d.exports.filter((e: any) => e.status === "done").length;
  const queue = d.exports.filter((e: any) => ["queued", "rendering"].includes(e.status));
  const stat = (label: string, v: number | string, Icon: any) => (
    <div className="card"><div className="flex items-center gap-2 text-muted text-sm"><Icon size={16} />{label}</div><div className="text-2xl font-semibold mt-2">{v}</div></div>
  );
  return (
    <>
      <PageTitle title="Dashboard" sub="Your projects, exports and AI setup at a glance." />
      <Link href="/new" className="btn-primary mb-5 !py-3 !px-5"><PlusCircle size={18} />Create new project</Link>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-5">
        {stat("Projects", d.projects.length, FolderOpen)}{stat("Generated clips", clips, Sparkles)}
        {stat("Exported videos", done, Film)}{stat("AI providers", d.prov.length, KeyRound)}
      </div>
      <div className="grid lg:grid-cols-2 gap-4">
        <section className="card">
          <h2 className="font-medium mb-3">Recent projects</h2>
          {d.projects.length === 0 ? <Empty icon={<FolderOpen />} title="No projects yet" hint="Create one to get started." /> :
            d.projects.slice(0, 5).map((p: any) => (
              <Link key={p.id} href={`/clips?project=${p.id}`} className="flex justify-between py-2 border-b border-line last:border-0 text-sm hover:text-brand">
                <span>{p.name}</span><span className="badge">{p.status}</span>
              </Link>))}
        </section>
        <section className="card">
          <h2 className="font-medium mb-3">Processing queue</h2>
          {queue.length === 0 ? <p className="text-sm text-muted">Nothing rendering.</p> :
            queue.map((e: any) => <div key={e.id} className="flex justify-between text-sm py-1"><span>Export {e.id.slice(0, 6)}</span><span className="badge">{e.status}</span></div>)}
        </section>
        <section className="card">
          <h2 className="font-medium mb-3">AI provider status</h2>
          {d.prov.length === 0 ? <p className="text-sm text-muted">No provider configured. <Link className="text-accent" href="/api-manager">Add one</Link>.</p> :
            d.prov.map((p: any) => (
              <div key={p.id} className="flex justify-between text-sm py-1">
                <span>{p.label}</span>
                <span className="badge">{!p.active ? "inactive" : p.last_test ? (p.last_test.ok ? "connected" : "error") : "untested"}</span>
              </div>))}
        </section>
        <section className="card">
          <h2 className="font-medium mb-3">System</h2>
          <div className="text-sm flex justify-between"><span>FFmpeg on server</span><span className="badge">{d.health.ffmpeg ? "available" : "missing"}</span></div>
          <p className="text-xs text-muted mt-3">Storage usage requires object-storage metrics and is not tracked in local mode.</p>
        </section>
      </div>
    </>
  );
}
