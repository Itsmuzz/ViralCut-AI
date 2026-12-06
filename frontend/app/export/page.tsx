"use client";
import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { api, downloadFile } from "@/lib/api";
import { DEFAULTS, loadEdit, saveEdit, type EditSettings } from "@/lib/edit";
import RenderForm from "@/components/RenderForm";
import { Empty, PageTitle, Spinner, useProject, useToast } from "@/components/ui";

export default function Export() {
  const toast = useToast();
  const { id, project } = useProject();
  const [s, setS] = useState<EditSettings>(DEFAULTS);
  const [items, setItems] = useState<any[] | null>(null);
  const load = () => api("/api/exports").then(setItems).catch((e) => toast("err", e.message));
  useEffect(() => { if (id) setS(loadEdit(id)); }, [id]);
  useEffect(() => { load(); const t = setInterval(() => load(), 3000); return () => clearInterval(t); }, []); // eslint-disable-line

  const selected: number[] = project?.settings?.selected || [];
  async function renderSelected() {
    for (const i of selected) {
      try { await api("/api/exports", { method: "POST", json: { project_id: id, clip_index: i, ...s } }); } catch (e: any) { toast("err", e.message); }
    }
    toast("ok", `${selected.length} export(s) queued`); load();
  }
  const dl = async (e: any) => {
    try { const full = await api(`/api/exports/${e.id}`); await downloadFile(full.download, `clip-${e.id.slice(0, 6)}.mp4`); } catch (err: any) { toast("err", err.message); }
  };

  return (
    <>
      <PageTitle title="Export center" sub="Render selected clips and download them. Download links are time-limited and signed." />
      {project && (
        <section className="card space-y-3 mb-5">
          <h2 className="font-medium">{project.name} · {selected.length} clip(s) selected</h2>
          <RenderForm s={s} set={(n) => { setS(n); id && saveEdit(id, n); }} />
          <button className="btn-primary" disabled={!selected.length} onClick={renderSelected}>Render selected clips</button>
          {!selected.length && <p className="text-xs text-muted">Select clips in the AI Clip Finder first.</p>}
        </section>)}
      {!items ? <Spinner label="Loading…" /> : items.length === 0 ? <Empty icon={<Download />} title="No exports yet" /> :
        <div className="grid gap-2">
          {items.map((e) => (
            <div key={e.id} className="card !p-3 flex flex-wrap justify-between items-center gap-2 text-sm">
              <div>Export {e.id.slice(0, 6)} · clip {e.clip_index + 1} · {e.options.aspect} {e.options.resolution}<div className="text-xs text-muted">{new Date(e.created_at).toLocaleString()}{e.error ? ` · ${e.error}` : ""}</div></div>
              <div className="flex gap-2 items-center"><span className="badge">{e.status}</span>
                {e.status === "done" && <>
                  <button className="btn-ghost" onClick={() => dl(e)}>MP4</button>
                  {e.has_captions && <button className="btn-ghost" onClick={() => downloadFile(`/api/exports/${e.id}/captions.ass`, "captions.ass").catch((x) => toast("err", x.message))}>Subtitles</button>}
                </>}</div>
            </div>))}
        </div>}
    </>
  );
}
