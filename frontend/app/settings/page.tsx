"use client";
import { useEffect, useState } from "react";
import { API, api } from "@/lib/api";
import { PageTitle } from "@/components/ui";

export default function Settings() {
  const [h, setH] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api("/api/health").then(setH).catch((e) => setErr(e.message)); }, []);
  return (
    <>
      <PageTitle title="Settings" />
      <section className="card space-y-2 text-sm">
        <div className="flex justify-between"><span>Backend URL</span><code className="text-muted">{API}</code></div>
        <div className="flex justify-between"><span>Backend status</span><span className="badge">{err ? "unreachable" : h ? "online" : "checking…"}</span></div>
        <div className="flex justify-between"><span>FFmpeg</span><span className="badge">{h ? (h.ffmpeg ? "available" : "missing") : "—"}</span></div>
        {err && <p className="text-red-300">{err}</p>}
        <p className="text-xs text-muted pt-2">The backend URL is set at build time with NEXT_PUBLIC_API_URL. Provider keys are managed in API Manager and never stored in the browser.</p>
      </section>
    </>
  );
}
