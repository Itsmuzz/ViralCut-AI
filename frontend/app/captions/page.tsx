"use client";
import { useEffect, useState } from "react";
import { api, fmtTime } from "@/lib/api";
import { loadEdit, saveEdit, TEMPLATES, type EditSettings, DEFAULTS } from "@/lib/edit";
import { NeedProject, PageTitle, Spinner, useProject, useToast } from "@/components/ui";

export default function Captions() {
  const toast = useToast();
  const { id, project, reload, error } = useProject();
  const [s, setS] = useState<EditSettings>(DEFAULTS);
  const [segs, setSegs] = useState<any[]>([]);
  useEffect(() => { if (id) setS(loadEdit(id)); }, [id]);
  useEffect(() => { if (project) setSegs(project.transcript || []); }, [project?.id, project?.updated_at]); // eslint-disable-line
  if (!id) return <NeedProject />;
  if (error) return <div className="card text-red-300">{error}</div>;
  if (!project) return <Spinner label="Loading…" />;

  const upd = (p: Partial<EditSettings>) => { const n = { ...s, ...p }; setS(n); saveEdit(id, n); };
  const ov = (k: string, v: any) => upd({ caption_overrides: { ...s.caption_overrides, [k]: v } });
  const save = async () => { try { await api(`/api/projects/${id}/transcript`, { method: "PUT", json: { segments: segs } }); toast("ok", "Transcript saved"); reload(); } catch (e: any) { toast("err", e.message); } };
  const hasWords = !!project.words?.length;

  return (
    <>
      <PageTitle title="Caption studio" sub="Template and style apply when you render. Edit the text below to fix mistakes before export." />
      <div className="grid lg:grid-cols-2 gap-4">
        <section className="card space-y-3">
          <h2 className="font-medium">Style</h2>
          <div className="flex flex-wrap gap-2">{TEMPLATES.map((t) => <button key={t} onClick={() => upd({ caption_template: t, caption_overrides: {} })} className={`badge capitalize ${s.caption_template === t ? "!border-brand !text-white" : ""}`}>{t.replace("_", " ")}</button>)}</div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Font size</label><input className="input" type="number" min={24} max={140} placeholder="template default" value={s.caption_overrides.size ?? ""} onChange={(e) => ov("size", e.target.value ? +e.target.value : undefined)} /></div>
            <div><label className="label">Position</label>
              <select className="input" value={s.caption_overrides.position ?? ""} onChange={(e) => ov("position", e.target.value || undefined)}><option value="">Template default</option><option value="top">Top</option><option value="middle">Middle</option><option value="bottom">Bottom</option></select></div>
            <div><label className="label">Text colour</label><input className="input !p-1 h-10" type="color" value={s.caption_overrides.color ?? "#ffffff"} onChange={(e) => ov("color", e.target.value)} /></div>
            <div><label className="label">Highlight colour</label><input className="input !p-1 h-10" type="color" value={s.caption_overrides.highlight ?? "#a855f7"} onChange={(e) => ov("highlight", e.target.value)} /></div>
            <div><label className="label">Outline</label><input className="input" type="number" min={0} max={10} value={s.caption_overrides.outline ?? ""} onChange={(e) => ov("outline", e.target.value ? +e.target.value : undefined)} /></div>
            <div><label className="label">Font</label><input className="input" placeholder="DejaVu Sans" value={s.caption_overrides.font ?? ""} onChange={(e) => ov("font", e.target.value || undefined)} /></div>
          </div>
          <label className="flex gap-2 text-sm items-center"><input type="checkbox" className="accent-brand" checked={s.caption_overrides.highlight_words ?? true} onChange={(e) => ov("highlight_words", e.target.checked)} />Highlight the active word</label>
          <p className="text-xs text-muted">{hasWords ? "Word-level timestamps available: captions animate word by word." : "No word-level timestamps for this transcript (imported SRT/VTT), so captions render sentence by sentence. Auto-transcribe to get word timing."} Fonts must exist on the render server; Hindi, Gujarati and Urdu need a Noto font installed (the Docker image includes them).</p>
        </section>
        <section className="card space-y-2">
          <div className="flex justify-between items-center"><h2 className="font-medium">Transcript</h2><button className="btn-primary" onClick={save}>Save</button></div>
          <div className="max-h-[60vh] overflow-y-auto space-y-2 pr-1">
            {segs.length === 0 && <p className="text-sm text-muted">No transcript yet.</p>}
            {segs.map((g, i) => (
              <div key={i} className="flex gap-2 items-start"><span className="text-xs text-muted pt-2 w-12 shrink-0">{fmtTime(g.start)}</span>
                <textarea className="input" rows={2} value={g.text} onChange={(e) => setSegs(segs.map((x, k) => k === i ? { ...x, text: e.target.value } : x))} /></div>))}
          </div>
        </section>
      </div>
    </>
  );
}
