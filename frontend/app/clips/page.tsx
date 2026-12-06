"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Download, Sparkles, Wand2 } from "lucide-react";
import { API, api, downloadFile, fmtTime } from "@/lib/api";
import { NeedProject, PageTitle, Spinner, useProject, useToast } from "@/components/ui";

const SORTS = [["score", "Highest score"], ["shortest", "Shortest"], ["longest", "Longest"], ["hook", "Best hooks"],
  ["educational", "Educational"], ["entertainment", "Entertainment"], ["emotional", "Emotional"]];

export default function Clips() {
  const toast = useToast();
  const { id, project, reload, error } = useProject();
  const [providers, setProviders] = useState<any[]>([]);
  const [pid, setPid] = useState("");
  const [sort, setSort] = useState("score");
  const [busy, setBusy] = useState("");
  const [rejected, setRejected] = useState<string[]>([]);

  useEffect(() => { api("/api/providers").then((r) => { setProviders(r.items); if (r.items[0]) setPid(r.items[0].id); }).catch(() => {}); }, []);
  useEffect(() => { if (project?.provider_id) setPid(project.provider_id); }, [project?.provider_id]);

  if (!id) return <NeedProject />;
  if (error) return <div className="card text-red-300">{error}</div>;
  if (!project) return <Spinner label="Loading…" />;

  async function transcribe() {
    setBusy("transcribe");
    try {
      let job = await api("/api/transcription/start", { method: "POST", json: { project_id: id } });
      while (["queued", "running"].includes(job.status)) { await new Promise((r) => setTimeout(r, 1500)); job = await api(`/api/jobs/${job.id}`); }
      job.status === "done" ? toast("ok", "Transcription finished") : toast("err", job.error || "Transcription failed");
      reload();
    } catch (e: any) { toast("err", e.message); }
    setBusy("");
  }

  async function analyze() {
    setBusy("analyze");
    try {
      const r = await api("/api/clips/analyze", { method: "POST", json: { project_id: id, provider_id: pid || null } });
      setRejected(r.rejected || []);
      toast("ok", `${r.clips.length} clip candidates`);
      reload();
    } catch (e: any) { toast("err", e.message); }
    setBusy("");
  }

  const sorted = (() => {
    const c = [...(project.clips || [])];
    const by: Record<string, (a: any, b: any) => number> = {
      score: (a, b) => b.viral_score - a.viral_score, shortest: (a, b) => a.duration - b.duration,
      longest: (a, b) => b.duration - a.duration, hook: (a, b) => b.scores.hook - a.scores.hook };
    if (by[sort]) return c.sort(by[sort]);
    return c.sort((a, b) => Number(b.category === sort) - Number(a.category === sort) || b.viral_score - a.viral_score);
  })();
  const toggle = async (i: number) => {
    const cur: number[] = project.settings?.selected || [];
    const next = cur.includes(i) ? cur.filter((k) => k !== i) : [...cur, i];
    try { await api(`/api/projects/${id}/settings`, { method: "PUT", json: { settings: { ...project.settings, selected: next } } }); reload(); }
    catch (e: any) { toast("err", e.message); }
  };
  const selected: number[] = project.settings?.selected || [];

  return (
    <>
      <PageTitle title="AI clip finder" sub={project.name} />
      <section className="card mb-4 space-y-3">
        <div className="flex flex-wrap gap-2 items-center">
          <span className="text-sm">Transcript: {project.transcript?.length ? `${project.transcript.length} segments` : "none"}</span>
          <button className="btn-ghost" onClick={transcribe} disabled={!!busy || !project.source}>{busy === "transcribe" ? <Spinner label="Transcribing…" /> : "Auto-transcribe"}</button>
          {project.transcript?.length > 0 && <button className="btn-ghost" onClick={() => downloadFile(`/api/projects/${id}/transcript.srt`, "transcript.srt")}><Download size={14} />SRT</button>}
          <Link href="/captions" className="btn-ghost">Edit transcript</Link>
        </div>
        <div className="flex flex-wrap gap-2 items-end">
          <div className="flex-1 min-w-48"><label className="label">AI provider</label>
            <select className="input" value={pid} onChange={(e) => setPid(e.target.value)}>
              <option value="">{providers.length ? "Select…" : "No providers — add one in API Manager"}</option>
              {providers.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
            </select></div>
          <button className="btn-primary" onClick={analyze} disabled={!!busy || !project.transcript?.length}>{busy === "analyze" ? <Spinner label="Analysing…" /> : <><Wand2 size={16} />Find clips</>}</button>
        </div>
        {!project.transcript?.length && <p className="text-xs text-muted">Import a transcript or run auto-transcribe first. Timestamps always come from the transcript, never from the model’s guess.</p>}
      </section>

      {sorted.length > 0 && (
        <>
          <div className="flex flex-wrap items-center gap-2 mb-3">
            {SORTS.map(([k, l]) => <button key={k} onClick={() => setSort(k)} className={`badge ${sort === k ? "!border-brand !text-white" : ""}`}>{l}</button>)}
          </div>
          <p className="text-xs text-muted mb-3">Scores are AI-generated estimates of clip quality, not predictions of views or virality.</p>
          <div className="grid gap-3">
            {sorted.map((c: any) => {
              const i = project.clips.indexOf(c);
              return (
                <div key={i} className={`card ${selected.includes(i) ? "!border-brand" : ""}`}>
                  <div className="flex justify-between gap-3">
                    <div><div className="font-medium">{c.title}</div>
                      <div className="text-xs text-muted">{fmtTime(c.start)}–{fmtTime(c.end)} · {c.duration.toFixed(0)}s · <span className="badge">{c.category}</span></div></div>
                    <div className="text-right"><div className="text-2xl font-semibold text-brand">{c.viral_score}</div><div className="text-[10px] text-muted">AI estimate</div></div>
                  </div>
                  {c.hook && <p className="text-sm mt-2"><span className="text-accent">Hook:</span> {c.hook}</p>}
                  {c.reason && <p className="text-sm text-muted mt-1">{c.reason}</p>}
                  <div className="flex gap-2 mt-3">
                    <button className={selected.includes(i) ? "btn-primary" : "btn-ghost"} onClick={() => toggle(i)}>{selected.includes(i) ? "Selected" : "Select"}</button>
                    <Link href={`/editor?project=${id}&clip=${i}`} className="btn-ghost">Edit</Link>
                  </div>
                </div>);
            })}
          </div>
        </>)}
      {rejected.length > 0 && <details className="mt-4 text-xs text-muted"><summary>{rejected.length} AI suggestions rejected (invalid timestamps)</summary>{rejected.map((r) => <div key={r}>{r}</div>)}</details>}
    </>
  );
}
