"use client";
import { useEffect, useState } from "react";
import { KeyRound, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { Empty, PageTitle, Spinner, useToast } from "@/components/ui";

export default function ApiManager() {
  const toast = useToast();
  const [data, setData] = useState<any>(null);
  const [f, setF] = useState({ provider: "openrouter", api_key: "", base_url: "", label: "" });
  const load = () => api("/api/providers").then(setData).catch((e) => toast("err", e.message));
  useEffect(() => { load(); }, []); // eslint-disable-line
  const act = async (fn: () => Promise<any>, ok?: string) => { try { const r = await fn(); ok && toast("ok", ok); await load(); return r; } catch (e: any) { toast("err", e.message); } };

  if (!data) return <Spinner label="Loading…" />;
  return (
    <>
      <PageTitle title="API manager" sub="Keys are sent once over HTTPS, encrypted on the server, and never shown again." />
      <form className="card grid sm:grid-cols-2 gap-3 mb-5" onSubmit={async (e) => {
        e.preventDefault();
        const r = await act(() => api("/api/providers", { method: "POST", json: { ...f, base_url: f.base_url || null, label: f.label || null } }), "Provider added");
        if (r !== undefined) setF({ ...f, api_key: "" });
      }}>
        <div><label className="label">Provider</label>
          <select className="input" value={f.provider} onChange={(e) => setF({ ...f, provider: e.target.value })}>
            {data.presets.map((p: string) => <option key={p}>{p}</option>)}</select></div>
        <div><label className="label">Label (optional)</label><input className="input" value={f.label} onChange={(e) => setF({ ...f, label: e.target.value })} /></div>
        <div><label className="label">API key</label><input className="input" type="password" autoComplete="off" value={f.api_key} onChange={(e) => setF({ ...f, api_key: e.target.value })} required minLength={4} /></div>
        {f.provider === "custom" && <div><label className="label">Base URL (https, OpenAI-compatible)</label><input className="input" value={f.base_url} onChange={(e) => setF({ ...f, base_url: e.target.value })} required /></div>}
        <div className="sm:col-span-2"><button className="btn-primary"><KeyRound size={16} />Add provider</button></div>
      </form>

      {data.items.length === 0 ? <Empty icon={<KeyRound />} title="No providers yet" hint="Add OpenRouter, Gemini, OpenAI, Groq or a custom endpoint." /> :
        <div className="grid gap-3">
          {data.items.map((p: any) => (
            <div key={p.id} className="card space-y-2">
              <div className="flex flex-wrap justify-between gap-2 items-center">
                <div><div className="font-medium">{p.label} <span className="badge">{p.provider}</span></div>
                  <div className="text-xs text-muted">Key {p.key_hint} {p.last_test && (p.last_test.ok ? `· connected (${p.last_test.models} models)` : `· ${p.last_test.error}`)}</div></div>
                <div className="flex gap-2">
                  <button className="btn-ghost" onClick={() => act(async () => { const r = await api("/api/providers/test", { method: "POST", json: { provider_id: p.id } }); toast(r.ok ? "ok" : "err", r.ok ? `Connected · ${r.model_count} models` : r.error); }) }>Test</button>
                  <button className="btn-ghost" onClick={() => act(() => api(`/api/providers/${p.id}`, { method: "PATCH", json: { active: !p.active } }))}>{p.active ? "Deactivate" : "Activate"}</button>
                  <button className="btn-ghost" onClick={() => { const k = prompt("New API key"); if (k) act(() => api(`/api/providers/${p.id}`, { method: "PATCH", json: { api_key: k } }), "Key updated"); }}>Replace key</button>
                  <button className="btn-danger" onClick={() => confirm("Delete this provider?") && act(() => api(`/api/providers/${p.id}`, { method: "DELETE" }), "Deleted")}><Trash2 size={16} /></button>
                </div>
              </div>
            </div>))}
        </div>}
    </>
  );
}
