"use client";
import type { EditSettings } from "@/lib/edit";

type Props = { s: EditSettings; set: (s: EditSettings) => void; full?: boolean };

const Range = ({ label, v, min, max, step, onChange, unit = "" }: any) => (
  <div><label className="label">{label}: {v}{unit}</label>
    <input type="range" className="w-full accent-brand" min={min} max={max} step={step} value={v} onChange={(e) => onChange(parseFloat(e.target.value))} /></div>
);

export default function RenderForm({ s, set, full }: Props) {
  const up = (p: Partial<EditSettings>) => set({ ...s, ...p });
  return (
    <div className="grid sm:grid-cols-2 gap-3">
      <div><label className="label">Aspect ratio</label>
        <select className="input" value={s.aspect} onChange={(e) => up({ aspect: e.target.value })}>
          <option value="9:16">9:16 · Shorts / Reels / TikTok</option><option value="16:9">16:9 · YouTube</option>
          <option value="1:1">1:1 · Square</option><option value="4:5">4:5 · Instagram</option></select></div>
      <div><label className="label">Resolution (short side)</label>
        <select className="input" value={s.resolution} onChange={(e) => up({ resolution: e.target.value })}>
          <option value="720p">720p</option><option value="1080p">1080p</option><option value="source">Source-compatible</option></select></div>
      <div><label className="label">Frame rate</label>
        <select className="input" value={s.fps ?? ""} onChange={(e) => up({ fps: e.target.value ? +e.target.value : null })}>
          <option value="">Source</option><option value="24">24</option><option value="30">30</option><option value="60">60</option></select></div>
      <div><label className="label">Quality</label>
        <select className="input" value={s.quality} onChange={(e) => up({ quality: e.target.value })}>
          <option value="low">Low (small file)</option><option value="medium">Medium</option><option value="high">High</option></select></div>
      {full && (<>
        <Range label="Crop focus (left → right)" v={s.crop_x} min={0} max={1} step={0.05} onChange={(v: number) => up({ crop_x: v })} />
        <Range label="Zoom" v={s.zoom} min={1} max={2} step={0.05} unit="×" onChange={(v: number) => up({ zoom: v })} />
        <Range label="Fade in" v={s.fade_in} min={0} max={3} step={0.1} unit="s" onChange={(v: number) => up({ fade_in: v })} />
        <Range label="Fade out" v={s.fade_out} min={0} max={3} step={0.1} unit="s" onChange={(v: number) => up({ fade_out: v })} />
        <Range label="Volume" v={s.volume} min={0} max={2} step={0.05} unit="×" onChange={(v: number) => up({ volume: v })} />
      </>)}
      <label className="flex items-center gap-2 text-sm sm:col-span-2"><input type="checkbox" className="accent-brand" checked={s.subtitles} onChange={(e) => up({ subtitles: e.target.checked })} />Burn-in subtitles</label>
    </div>
  );
}
