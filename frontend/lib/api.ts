export const API = (process.env.NEXT_PUBLIC_API_URL || (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "")).replace(/\/+$/, "");

function apiUrl(path: string) {
  if (!API) throw new ApiError(0, "Backend URL is not configured. Set NEXT_PUBLIC_API_URL to your deployed backend URL.");
  return `${API}${path}`;
}

// The session token is kept in memory + sessionStorage. Provider API keys are NEVER stored client-side:
// they are sent once to the backend, encrypted there, and only a masked hint comes back.
let token: string | null = null;
export function getToken() {
  if (token) return token;
  try { token = sessionStorage.getItem("vc_token"); } catch {}
  return token;
}
export function setToken(t: string | null) {
  token = t;
  try { t ? sessionStorage.setItem("vc_token", t) : sessionStorage.removeItem("vc_token"); } catch {}
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T = any>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const t = getToken();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  let body = init.body;
  if (init.json !== undefined) { headers.set("Content-Type", "application/json"); body = JSON.stringify(init.json); }
  const url = apiUrl(path);
  let res: Response;
  try { res = await fetch(url, { ...init, headers, body }); }
  catch { throw new ApiError(0, "Cannot reach the server. Check the backend URL and whether the backend is running."); }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = (data as any).detail;
    throw new ApiError(res.status, typeof d === "string" ? d : "Request failed");
  }
  return data as T;
}

export async function devLogin(userId: string) {
  const r = await api<{ token: string }>("/api/auth/dev-login", { method: "POST", json: { user_id: userId } });
  setToken(r.token);
}

export async function downloadFile(path: string, filename: string) {
  const res = await fetch(apiUrl(path), { headers: { Authorization: `Bearer ${getToken()}` } });
  if (!res.ok) throw new ApiError(res.status, "Download failed or link expired");
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
}

export function uploadVideo(projectId: string, file: File, onProgress: (pct: number) => void) {
  return new Promise<any>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    try { xhr.open("POST", apiUrl(`/api/videos/upload?project_id=${encodeURIComponent(projectId)}`)); }
    catch (error) { reject(error); return; }
    xhr.setRequestHeader("Authorization", `Bearer ${getToken()}`);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((e.loaded / e.total) * 100));
    xhr.onload = () => {
      let data: any = {};
      try { data = JSON.parse(xhr.responseText); } catch {}
      xhr.status < 300 ? resolve(data) : reject(new ApiError(xhr.status, typeof data.detail === "string" ? data.detail : "Upload failed"));
    };
    xhr.onerror = () => reject(new ApiError(0, "Upload failed: cannot reach the backend"));
    const fd = new FormData();
    fd.append("file", file);
    xhr.send(fd);
  });
}

export const fmtTime = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
