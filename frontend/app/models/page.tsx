"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Empty, PageTitle, Spinner, useToast } from "@/components/ui";
import { Cpu } from "lucide-react";

const LABELS: Record<string, string> = { video_analysis: "Video analysis", transcript_analysis: "Transcript analysis", highlight_detection: "Highlight detection",
  title_generation: "Title generation", description_generation: "Description generation", caption_translation: "Caption translation", transcription: "Transcription (Whisper API)" };

function ProviderModels({ p, tasks, reload }: { p: any; tasks: string[]; reload: () => void }) {
  const toast = useToast();
  const [models, setModels] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const save = async (patch: any) => { try { await api(`/api/providers/${p.id}`, { method: "PATCH", json: patch }); reload(); } catch (e: any) { toast("err", e.message); } };
  const fetchModels = async () => { setLoading(true); try { setModels((await api("/api/providers/models", { method: "POST", json: { provider_id: p.id } })).models); } catch (e: any) { toast("err", `${e.message} — you can still type a model ID manually.`); } setLoading(false); };
  const picker = (value: string | null | undefined, onChange: (v: string) => void, id: string) => (
    <>
      <input className="input" list={`m-${p.id}`} defaultValue={value || ""} key={id + (value || "")} placeholder="model id" onBlur={(e) => e.target.value !== (value || "") && onChange(e.target.value)} />
    </>
  );
  return (
    <div className="card space-y-3">
      <div className="flex justify-between items-center"><div className="font-medium">{p.label} <span className="badge">{p.provider}</span></div>
        <button className="btn-ghost" onClick={fetchModels} disabled={loading}>{loading ? <Spinner /> : `Fetch models${models.length ? ` (${models.length})` : ""}`}</button></div>
      <datalist id={`m-${p.id}`}>{models.map((m) => <option key={m} value={m} />)}</datalist>
      <div className="grid sm:grid-cols-2 gap-3">
        <div><label className="label">Default model</label>{picker(p.default_model, (v) => save({ default_model: v }), "d")}</div>
        <div><label className="label">Fallback model</label>{picker(p.fallback_model, (v) => save({ fallback_model: v }), "f")}</div>
        {[...tasks, "transcription"].map((t) => (
          <div key={t}><label className="label">{LABELS[t] || t}</label>{picker(p.models?.[t], (v) => save({ models: { ...p.models, [t]: v } }), t)}</div>))}
      </div>
    </div>
  );
}

export default function Models() {
  const [d, setD] = useState<any>(null);
  const load = () => api("/api/providers").then(setD);
  useEffect(() => { load(); }, []);
  if (!d) return <Spinner label="Loading…" />;
  return (
    <>
      <PageTitle title="AI models" sub="Model catalogs are fetched live from each provider. You can always type a model ID manually. The language model returns timestamps; FFmpeg does the cutting." />
      {d.items.length === 0 ? <Empty icon={<Cpu />} title="No providers" hint="Add one in API Manager first." /> :
        <div className="grid gap-4">{d.items.map((p: any) => <ProviderModels key={p.id} p={p} tasks={d.tasks} reload={load} />)}</div>}
    </>
  );
}
