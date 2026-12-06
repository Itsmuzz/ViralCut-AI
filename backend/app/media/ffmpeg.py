"""Real media processing via FFmpeg/FFprobe. All commands use argument lists (no shell)."""
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings

ASPECTS = {"9:16": (9, 16), "16:9": (16, 9), "1:1": (1, 1), "4:5": (4, 5)}
HEIGHTS = {"720p": 720, "1080p": 1080}


class MediaError(Exception):
    pass


def probe(path: Path) -> dict:
    s = get_settings()
    try:
        r = subprocess.run([s.ffprobe_bin, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                           capture_output=True, text=True, timeout=60)
    except FileNotFoundError as e:
        raise MediaError("ffprobe is not installed") from e
    if r.returncode != 0:
        raise MediaError("File is not a readable video")
    data = json.loads(r.stdout)
    v = next((x for x in data.get("streams", []) if x["codec_type"] == "video"), None)
    if not v:
        raise MediaError("No video stream found")
    num, _, den = v.get("r_frame_rate", "30/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    return {"duration": float(data["format"].get("duration", 0)), "width": v["width"], "height": v["height"],
            "fps": round(fps, 2), "has_audio": any(x["codec_type"] == "audio" for x in data["streams"]),
            "codec": v.get("codec_name")}


def output_size(aspect: str, resolution: str, src_w: int, src_h: int) -> tuple[int, int]:
    if aspect not in ASPECTS:
        raise MediaError(f"Unsupported aspect ratio '{aspect}'")
    aw, ah = ASPECTS[aspect]
    if resolution == "source":
        short = min(src_w, src_h)
    elif resolution in HEIGHTS:
        short = HEIGHTS[resolution]
    else:
        raise MediaError(f"Unsupported resolution '{resolution}'")
    # `resolution` refers to the short side (1080p vertical => 1080x1920)
    if aw <= ah:
        w, h = short, round(short * ah / aw)
    else:
        h, w = short, round(short * aw / ah)
    return w - w % 2, h - h % 2


@dataclass
class RenderOptions:
    start: float
    end: float
    aspect: str = "9:16"
    resolution: str = "720p"
    fps: int | None = None
    crf: int = 23
    preset: str = "veryfast"
    crop_x: float = 0.5  # 0..1 horizontal focus of the crop window (speaker-focused/reframe)
    crop_y: float = 0.5
    zoom: float = 1.0  # >1 punches in
    fade_in: float = 0.0
    fade_out: float = 0.0
    volume: float = 1.0
    ass_path: Path | None = None
    music_path: Path | None = None
    music_volume: float = 0.15
    text_overlays: list[dict] | None = None  # [{"text","start","end","x","y","size","color"}]


def _esc_filter_path(p: Path) -> str:
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _esc_drawtext(t: str) -> str:
    return re.sub(r"([\\':%])", r"\\\1", t)


def build_command(src: Path, dst: Path, o: RenderOptions, info: dict) -> list[str]:
    s = get_settings()
    dur = o.end - o.start
    if dur <= 0 or o.start < 0 or o.end > info["duration"] + 0.5:
        raise MediaError("Invalid trim range for this video")
    ow, oh = output_size(o.aspect, o.resolution, info["width"], info["height"])
    # Crop window matching target aspect, optional zoom, positioned by crop_x/crop_y, then scale.
    target = ow / oh
    cw = f"if(gte(iw/ih,{target:.6f}),ih*{target:.6f},iw)/{max(o.zoom, 1.0)}"
    ch = f"if(gte(iw/ih,{target:.6f}),ih,iw/{target:.6f})/{max(o.zoom, 1.0)}"
    vf = [f"crop=w='{cw}':h='{ch}':x='(iw-ow)*{min(max(o.crop_x, 0), 1)}':y='(ih-oh)*{min(max(o.crop_y, 0), 1)}'",
          f"scale={ow}:{oh}:flags=lanczos", "setsar=1"]
    if o.fps:
        vf.append(f"fps={o.fps}")
    for t in o.text_overlays or []:
        vf.append(f"drawtext=text='{_esc_drawtext(t['text'])}':fontsize={int(t.get('size', 56))}:"
                  f"fontcolor={t.get('color', 'white')}:x=(w-text_w)*{t.get('x', 0.5)}:y=(h-text_h)*{t.get('y', 0.2)}:"
                  f"borderw=3:bordercolor=black:enable='between(t,{t.get('start', 0)},{t.get('end', dur)})'")
    if o.ass_path:
        vf.append(f"ass='{_esc_filter_path(o.ass_path)}'")
    if o.fade_in > 0:
        vf.append(f"fade=t=in:st=0:d={o.fade_in}")
    if o.fade_out > 0:
        vf.append(f"fade=t=out:st={max(dur - o.fade_out, 0)}:d={o.fade_out}")

    cmd = [s.ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{o.start}", "-t", f"{dur}", "-i", str(src)]
    af = [f"volume={o.volume}"]
    if o.fade_in > 0:
        af.append(f"afade=t=in:st=0:d={o.fade_in}")
    if o.fade_out > 0:
        af.append(f"afade=t=out:st={max(dur - o.fade_out, 0)}:d={o.fade_out}")
    if o.music_path:
        cmd += ["-stream_loop", "-1", "-i", str(o.music_path)]
        voice = "[0:a]" + ",".join(af) + "[v]" if info["has_audio"] else f"anullsrc=r=44100:cl=stereo,atrim=0:{dur}[v]"
        fc = f"[0:v]{','.join(vf)}[vo];{voice};[1:a]volume={o.music_volume},atrim=0:{dur}[m];" \
             f"[v][m]amix=inputs=2:duration=first:normalize=0[ao]"
        cmd += ["-filter_complex", fc, "-map", "[vo]", "-map", "[ao]"]
    else:
        cmd += ["-vf", ",".join(vf)]
        if info["has_audio"]:
            cmd += ["-af", ",".join(af)]
    cmd += ["-c:v", "libx264", "-preset", o.preset, "-crf", str(o.crf), "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-t", f"{dur}", str(dst)]
    return cmd


def render_clip(src: Path, dst: Path, o: RenderOptions, timeout: int = 1800) -> dict:
    info = probe(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = build_command(src, dst, o, info)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise MediaError("Render timed out") from e
    if r.returncode != 0 or not dst.exists():
        raise MediaError("FFmpeg failed: " + r.stderr.strip().splitlines()[-1][:300] if r.stderr.strip() else "FFmpeg failed")
    return probe(dst)


def detect_silences(path: Path, noise_db: int = -35, min_dur: float = 0.6) -> list[tuple[float, float]]:
    s = get_settings()
    r = subprocess.run([s.ffmpeg_bin, "-hide_banner", "-i", str(path), "-af", f"silencedetect=n={noise_db}dB:d={min_dur}",
                        "-f", "null", "-"], capture_output=True, text=True, timeout=600)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(starts, ends))


def detect_scenes(path: Path, threshold: float = 0.4) -> list[float]:
    s = get_settings()
    r = subprocess.run([s.ffmpeg_bin, "-hide_banner", "-i", str(path), "-vf", f"select='gt(scene,{threshold})',showinfo",
                        "-an", "-f", "null", "-"], capture_output=True, text=True, timeout=900)
    return [float(x) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]


def extract_audio(src: Path, dst: Path) -> Path:
    s = get_settings()
    r = subprocess.run([s.ffmpeg_bin, "-y", "-loglevel", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(dst)],
                       capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        raise MediaError("Audio extraction failed")
    return dst
