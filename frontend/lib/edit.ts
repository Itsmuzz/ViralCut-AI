// Editing settings live in sessionStorage per project and are also saved to the project (PUT /settings) on render.
export type EditSettings = {
  aspect: string; resolution: string; fps: number | null; quality: string; subtitles: boolean;
  caption_template: string; caption_overrides: Record<string, any>;
  crop_x: number; zoom: number; fade_in: number; fade_out: number; volume: number;
  text_overlays: { text: string; start: number; end: number; x: number; y: number; size: number; color: string }[];
};
export const DEFAULTS: EditSettings = {
  aspect: "9:16", resolution: "720p", fps: null, quality: "medium", subtitles: true,
  caption_template: "bold_creator", caption_overrides: {}, crop_x: 0.5, zoom: 1, fade_in: 0, fade_out: 0, volume: 1, text_overlays: [],
};
const key = (pid: string) => `vc_edit_${pid}`;
export function loadEdit(pid: string): EditSettings {
  try { return { ...DEFAULTS, ...JSON.parse(sessionStorage.getItem(key(pid)) || "{}") }; } catch { return DEFAULTS; }
}
export function saveEdit(pid: string, s: EditSettings) { try { sessionStorage.setItem(key(pid), JSON.stringify(s)); } catch {} }
export const TEMPLATES = ["minimal", "bold_creator", "podcast", "gaming", "documentary", "cinematic", "social_media"];
