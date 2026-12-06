"use client";
import { useEffect, useRef, useState } from "react";
import { Pause, Play, Plus, Redo2, Trash2, Undo2 } from "lucide-react";
import { API, api, downloadFile, fmtTime } from "@/lib/api";
import { DEFAULTS, loadEdit, saveEdit, type EditSettings } from "@/lib/edit";
import RenderForm from "@/components/RenderForm";
import { NeedProject, PageTitle, Spinner, useProject, useToast } from "@/components/ui";

export default function Editor() {
  const toast = useToast();
  const { id, project, error } = useProject();
  const video = useRef<HTMLVideoElement>(null);
  const [clipIdx, setClipIdx] = useState(0);
  const [src, setSrc] = useState("");
  const [trim, setTrim] = useState<[number, number]>([0, 1]);
  const [s, setS] = useState<EditSettings>(DEFAULTS);
  const [past, setPast] = useState<any[]>([]);
  const [future, setFuture] = useState<any[]>([]);
  const [playing, setPlaying] = useState(false);
  const [now, setNow] = useState(0);
  const [exp, setExp] = useState<any>(null);

  const state = { s, trim };
  const commit = (next: Partial<typeof state>) => { setPast([...past, state]); setFuture([]); if (next.s) { setS(next.s); id && saveEdit(id, next.s); } if (next.trim) setTrim(next.trim); };
  const undo = () => { const p = past[past.length - 1]; if (!p) return; setFuture([state, ...future]); setPast(past.slice(0, -1)); setS(p.s); setTrim(p.trim); };
  const redo = () => { const f = future[0]; if (!f) return; setPast([...past, state]); setFuture(future.slice(1)); setS(f.s); setTrim(f.trim); };

  useEffect(() => {
    if (!id || !project) return;
    setS(loadEdit(id));
    const q = parseInt(new URLSearchParams(window.location.search).get("clip") || "0");
    const i = Math.min(Math.max(q, 0), Math.max((project.clips?.length || 1) - 1, 0));
    setClipIdx(i);
    const c = project.clips?.[i];
    if (c) setTrim([c.start, c.end]);
    if (project.source?.video_id) api(`/api/videos/${project.source.video_id}/preview-url`).then((r) => setSrc(API + r.url)).catch((e) => toast("err", e.message));
  }, [id, project?.id]); // eslint-disable-line

  useEffect(() => {
    const v = video.current; if (!v) return;
    const tick = () => { setNow(v.currentTime); if (v.currentTime >= trim[1]) { v.pause(); setPlaying(false); } };
    v.addEventListener("timeupdate", tick); return () => v.removeEventListener("timeupdate", tick);
  }, [trim, src]);

  if (!id) return <NeedProject />;
  if (error) return <div className="card text-red-300">{error}</div>;
  if (!project) return <Spinner label="Loading…" />;
  const dur = project.source?.duration || 1;
  const clip = project.clips?.[clipIdx];
  if (!clip) return <div className="card text-sm text-muted">Find clips first, then open one in the editor.</div>;
  const ar = ({ "9:16": "9/16", "16:9": "16/9", "1:1": "1/1", "4:5": "4/5" } as any)[s.aspect];

  const toggle = () => { const v = video.current!; if (v.paused) { if (v.currentTime < trim[0] || v.currentTime >= trim[1]) v.currentTime = trim[0]; v.play(); setPlaying(true); } else { v.pause(); setPlaying(false); } };

  async function render() {
    try {
      await api(`/api/projects/${id}/settings`, { method: "PUT", json: { settings: { ...project.settings, edit: s } } });
      let e = await api("/api/exports", { method: "POST", json: { project_id: id, clip_index: clipIdx, ...s, trim_start: trim[0], trim_end: trim[1] } });
      setExp(e);
      while (["queued", "rendering"].includes(e.status)) { await new Promise((r) => setTimeout(r, 1200)); e = await api(`/api/exports/${e.id}`); setExp(e); }
      e.status === "done" ? toast("ok", "Render complete") : toast("err", e.error || "Render failed");
    } catch (err: any) { toast("err", err.message); }
  }

  return (
    <>
      <PageTitle title="Video editor" sub={`${project.name} · clip ${clipIdx + 1}: ${clip.title}`} />
      <div className="grid lg:grid-cols-[minmax(0,1fr)_380px] gap-4">
        <section className="card space-y-3">
          <div className="mx-auto max-h-[60vh] bg-black rounded-xl overflow-hidden relative" style={{ aspectRatio: ar, maxWidth: s.aspect === "16:9" ? "100%" : 320 }}>
            {src ? <video ref={video} src={src} playsInline className="w-full h-full" style={{ objectFit: "cover", objectPosition: `${s.crop_x * 100}% 50%`, transform: `scale(${s.zoom})` }} />
              : <div className="grid place-items-center h-full"><Spinner /></div>}
            {s.text_overlays.map((t, i) => now >= trim[0] + t.start && now <= trim[0] + t.end && (
              <div key={i} className="absolute left-0 right-0 text-center font-bold" style={{ top: `${t.y * 100}%`, color: t.color, fontSize: t.size / 4, textShadow: "0 0 4px #000" }}>{t.text}</div>))}
          </div>
          <p className="text-xs text-muted text-center">Preview approximates the crop; final output is rendered by FFmpeg.</p>
          <div className="flex items-center gap-2 justify-center">
            <button className="btn-ghost" onClick={undo} disabled={!past.length} aria-label="Undo"><Undo2 size={16} /></button>
            <button className="btn-primary" onClick={toggle}>{playing ? <Pause size={16} /> : <Play size={16} />}</button>
            <button className="btn-ghost" onClick={redo} disabled={!future.length} aria-label="Redo"><Redo2 size={16} /></button>
          </div>
          {/* timeline */}
          <div>
            <div className="relative h-10 rounded-xl bg-bg border border-line overflow-hidden" onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); if (video.current) video.current.currentTime = ((e.clientX - r.left) / r.width) * dur; }}>
              <div className="absolute inset-y-0 bg-brand/30 border-x-2 border-brand" style={{ left: `${(trim[0] / dur) * 100}%`, width: `${((trim[1] - trim[0]) / dur) * 100}%` }} />
              <div className="absolute inset-y-0 w-0.5 bg-accent" style={{ left: `${(now / dur) * 100}%` }} />
            </div>
            <div className="grid sm:grid-cols-2 gap-3 mt-3">
              <div><label className="label">Trim start: {fmtTime(trim[0])}</label>
                <input type="range" className="w-full accent-brand" min={0} max={dur} step={0.1} value={trim[0]} onChange={(e) => commit({ trim: [Math.min(+e.target.value, trim[1] - 1), trim[1]] })} /></div>
              <div><label className="label">Trim end: {fmtTime(trim[1])}</label>
                <input type="range" className="w-full accent-brand" min={0} max={dur} step={0.1} value={trim[1]} onChange={(e) => commit({ trim: [trim[0], Math.max(+e.target.value, trim[0] + 1)] })} /></div>
            </div>
          </div>
        </section>

        <section className="space-y-4">
          <div className="card space-y-3"><h2 className="font-medium">Output</h2><RenderForm s={s} set={(n) => commit({ s: n })} full /></div>
          <div className="card space-y-2">
            <div className="flex justify-between items-center"><h2 className="font-medium">Text overlays</h2>
              <button className="btn-ghost !py-1" onClick={() => commit({ s: { ...s, text_overlays: [...s.text_overlays, { text: "🔥 Wow", start: 0, end: 3, x: 0.5, y: 0.2, size: 64, color: "white" }] } })}><Plus size={14} />Add</button></div>
            {s.text_overlays.length === 0 && <p className="text-xs text-muted">Emoji work too — they render with the font on the server.</p>}
            {s.text_overlays.map((t, i) => (
              <div key={i} className="flex gap-2 items-center">
                <input className="input" value={t.text} onChange={(e) => commit({ s: { ...s, text_overlays: s.text_overlays.map((x, k) => k === i ? { ...x, text: e.target.value } : x) } })} />
                <input className="input !w-16" type="number" min={0} value={t.start} title="start (s)" onChange={(e) => commit({ s: { ...s, text_overlays: s.text_overlays.map((x, k) => k === i ? { ...x, start: +e.target.value } : x) } })} />
                <input className="input !w-16" type="number" min={0} value={t.end} title="end (s)" onChange={(e) => commit({ s: { ...s, text_overlays: s.text_overlays.map((x, k) => k === i ? { ...x, end: +e.target.value } : x) } })} />
                <button className="btn-danger !p-2" onClick={() => commit({ s: { ...s, text_overlays: s.text_overlays.filter((_, k) => k !== i) } })}><Trash2 size={14} /></button>
              </div>))}
          </div>
          <div className="card space-y-3">
            <button className="btn-primary w-full" onClick={render} disabled={!!exp && ["queued", "rendering"].includes(exp.status)}>
              {exp && ["queued", "rendering"].includes(exp.status) ? <Spinner label="Rendering with FFmpeg…" /> : "Render clip"}</button>
            {exp?.status === "done" && <button className="btn-ghost w-full" onClick={() => downloadFile(exp.download, "clip.mp4").catch((e) => toast("err", e.message))}>Download MP4</button>}
            {exp?.status === "failed" && <p className="text-sm text-red-300">{exp.error}</p>}
          </div>
        </section>
      </div>
    </>
  );
}
