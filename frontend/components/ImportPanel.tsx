"use client";
import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { UploadCloud } from "lucide-react";
import { api, fmtTime, uploadVideo } from "@/lib/api";
import { Spinner, useToast } from "./ui";

export default function ImportPanel({ youtube = false }: { youtube?: boolean }) {
  const toast = useToast();
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [meta, setMeta] = useState<any>(null);
  const [file, setFile] = useState<File | null>(null);
  const [transcript, setTranscript] = useState("");
  const [pct, setPct] = useState(0);
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);

  async function inspect() {
    try { setMeta(await api("/api/videos/youtube/inspect", { method: "POST", json: { url } })); if (!name) setName(""); }
    catch (e: any) { setMeta(null); toast("err", e.message); }
  }

  async function create() {
    if (!file) return toast("err", "Choose a video file first");
    setBusy(true);
    try {
      const p = await api("/api/projects", { method: "POST", json: { name: name || meta?.title || file.name } });
      const v = await uploadVideo(p.id, file, setPct);
      toast("ok", `Uploaded · ${fmtTime(v.duration)} · ${v.width}×${v.height}`);
      if (transcript.trim()) {
        await api("/api/transcription/import", { method: "POST", json: { project_id: p.id, text: transcript } });
        toast("ok", "Transcript imported");
      }
      sessionStorage.setItem("vc_project", p.id);
      router.push(`/clips?project=${p.id}`);
    } catch (e: any) { toast("err", e.message); setBusy(false); }
  }

  return (
    <div className="space-y-4">
      {youtube && (
        <section className="card space-y-3">
          <h2 className="font-medium">YouTube link</h2>
          <div className="flex gap-2"><input className="input" placeholder="https://www.youtube.com/watch?v=…" value={url} onChange={(e) => setUrl(e.target.value)} />
            <button className="btn-ghost" onClick={inspect} disabled={!url}>Inspect</button></div>
          {meta && (
            <div className="flex gap-3 text-sm">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={meta.thumbnail} alt="" className="w-40 rounded-xl border border-line" />
              <div><div className="font-medium">{meta.title || "Title unavailable"}</div><div className="text-muted">{meta.channel}</div><div className="text-xs text-muted mt-2">{meta.note}</div></div>
            </div>)}
          <p className="text-xs text-muted">ViralCut reads public metadata only. It does not download YouTube videos or bypass any access control — upload a copy you are authorised to use below, and paste the transcript if you have one.</p>
        </section>)}
      <section className="card space-y-3">
        <div><label className="label">Project name</label><input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder="My podcast episode" /></div>
        <div onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); setFile(e.dataTransfer.files[0] || null); }}
          onClick={() => input.current?.click()}
          className={`border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition ${drag ? "border-brand bg-brand/10" : "border-line hover:border-muted"}`}>
          <UploadCloud className="mx-auto mb-2 text-muted" />
          <div className="text-sm">{file ? `${file.name} · ${(file.size / 1048576).toFixed(1)} MB` : "Drag & drop a video, or tap to choose"}</div>
          <div className="text-xs text-muted mt-1">MP4, MOV, MKV, WEBM</div>
          <input ref={input} type="file" hidden accept=".mp4,.mov,.mkv,.webm,video/*" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        </div>
        {busy && <div className="h-2 rounded bg-line overflow-hidden"><div className="h-full bg-brand transition-all" style={{ width: `${pct}%` }} /></div>}
        <div><label className="label">Transcript (optional — SRT, VTT, JSON, or “mm:ss text” lines)</label>
          <textarea className="input h-32 font-mono" value={transcript} onChange={(e) => setTranscript(e.target.value)} /></div>
        <button className="btn-primary" onClick={create} disabled={busy}>{busy ? <Spinner label={`Uploading ${pct}%`} /> : "Create project"}</button>
      </section>
    </div>
  );
}
