import { PageTitle } from "@/components/ui";

const steps = [
  ["Create a project", "Upload a video you are authorised to use (MP4, MOV, MKV, WEBM). Paste a transcript, or auto-transcribe later."],
  ["Add an AI provider", "API Manager → add a key (OpenRouter, Gemini, OpenAI, Groq or a custom OpenAI-compatible endpoint), press Test, then pick models in AI Models."],
  ["Find clips", "AI Clip Finder → Find clips. The model proposes timestamps; the server rejects any that don't match the transcript."],
  ["Edit", "Open a clip in the editor: trim, aspect ratio, crop focus, zoom, fades, volume, text overlays. Style captions in Caption Studio."],
  ["Export", "Render from the editor or the Export Center and download the MP4 (and subtitle file)."],
];
export default function Docs() {
  return (
    <>
      <PageTitle title="Documentation" sub="Full guides live in the repository’s docs/ folder." />
      <div className="grid gap-3">{steps.map(([t, d], i) => <div key={t} className="card"><div className="font-medium">{i + 1}. {t}</div><p className="text-sm text-muted mt-1">{d}</p></div>)}</div>
      <p className="text-xs text-muted mt-4">Viral scores are AI-generated estimates of clip quality, not predictions of views. Only import media you have the right to use; ViralCut does not download protected or private videos.</p>
    </>
  );
}
