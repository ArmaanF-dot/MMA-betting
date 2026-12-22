"""C1: frame cutter (ffmpeg, CPU) and timestamped grids.

coarse:   1 frame every 2 s over the whole video.
closeup:  about 5 frames per second inside short windows (e.g. around a position change).
Grids are PNG contact sheets with the video time (mm:ss.s) printed on every cell.
Walkouts / round breaks: detected as long stretches of near-static or near-black frames and dropped (`find_dead_spans`).
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

COARSE_STEP = 2.0
CLOSEUP_FPS = 5.0


@dataclass
class Frame:
    t: float
    path: Path


def probe_duration(video: Path | str) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video)],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def _cut(video, out_dir: Path, fps: float, start: float = 0.0, dur: float | None = None, width: int = 480, prefix="f") -> list[Frame]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}"]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-i", str(video), "-vf", f"fps={fps},scale={width}:-2", "-q:v", "3", str(out_dir / f"{prefix}_%06d.jpg")]
    subprocess.run(cmd, check=True)
    files = sorted(out_dir.glob(f"{prefix}_*.jpg"))
    # fps filter emits the first frame at ~ start + 0.5/fps; frame i is at start + (i + 0.5)/fps
    return [Frame(start + (i + 0.5) / fps, f) for i, f in enumerate(files)]


def cut_coarse(video, out_dir: Path, step: float = COARSE_STEP, width: int = 480) -> list[Frame]:
    return _cut(video, Path(out_dir) / "coarse", 1.0 / step, width=width, prefix="c")


def cut_closeup(video, out_dir: Path, windows: list[tuple[float, float]], fps: float = CLOSEUP_FPS, width: int = 640) -> list[Frame]:
    frames: list[Frame] = []
    for k, (a, b) in enumerate(windows):
        frames += _cut(video, Path(out_dir) / "closeup", fps, start=a, dur=max(b - a, 1.0 / fps), width=width, prefix=f"w{k:03d}")
    return frames


def frame_stats(frames: list[Frame]) -> list[tuple[float, float]]:
    """(mean brightness, mean abs difference to previous frame) per frame, on 32x18 thumbnails."""
    out, prev = [], None
    for f in frames:
        a = np.asarray(Image.open(f.path).convert("L").resize((32, 18)), float)
        out.append((a.mean(), 0.0 if prev is None else float(np.abs(a - prev).mean())))
        prev = a
    return out


def find_dead_spans(frames: list[Frame], min_len: float = 20.0, dark: float = 25.0, still: float = 0.8) -> list[tuple[float, float]]:
    """Spans (start, end) of at least `min_len` seconds that are near-black or near-static: walkouts graphics, breaks.

    Heuristic only: it can miss a break filled with moving crowd shots. A static graphic or black screen is caught."""
    st = frame_stats(frames)
    bad = [(b < dark) or (d < still and i > 0) for i, (b, d) in enumerate(st)]
    spans, i = [], 0
    while i < len(frames):
        if bad[i]:
            j = i
            while j + 1 < len(frames) and bad[j + 1]:
                j += 1
            if frames[j].t - frames[i].t >= min_len:
                spans.append((frames[i].t, frames[j].t))
            i = j + 1
        else:
            i += 1
    return spans


def drop_spans(frames: list[Frame], spans: list[tuple[float, float]]) -> list[Frame]:
    return [f for f in frames if not any(a <= f.t <= b for a, b in spans)]


def _stamp(img: Image.Image, text: str) -> Image.Image:
    img = img.copy()
    d = ImageDraw.Draw(img)
    w = 8 * len(text) + 8
    d.rectangle([0, 0, w, 16], fill=(0, 0, 0))
    d.text((4, 2), text, fill=(255, 255, 0))
    return img


def fmt_t(t: float) -> str:
    return f"{int(t // 60):02d}:{t % 60:04.1f}"


def make_grids(frames: list[Frame], out_dir: Path, cols: int = 4, rows: int = 3, cell_w: int = 480, prefix: str = "grid") -> list[dict]:
    """Pack frames into contact sheets. Returns [{path, times:[...], cols, rows}] so a reader can map cells to times."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    per = cols * rows
    grids = []
    for g in range(0, len(frames), per):
        chunk = frames[g:g + per]
        imgs = [Image.open(f.path).convert("RGB") for f in chunk]
        ch = int(imgs[0].height * cell_w / imgs[0].width)
        sheet = Image.new("RGB", (cols * cell_w, rows * ch))
        for k, (f, im) in enumerate(zip(chunk, imgs)):
            cell = _stamp(im.resize((cell_w, ch)), fmt_t(f.t))
            sheet.paste(cell, ((k % cols) * cell_w, (k // cols) * ch))
        p = out_dir / f"{prefix}_{g // per:04d}.png"
        sheet.save(p)
        grids.append({"path": str(p), "times": [round(f.t, 2) for f in chunk], "cols": cols, "rows": rows})
    return grids


def process_fight(video, out_dir: Path, drop_dead: bool = True) -> dict:
    """Coarse pass inputs for one fight: frames, dead spans removed, grids. Returns a manifest dict."""
    out_dir = Path(out_dir)
    frames = cut_coarse(video, out_dir)
    dead = find_dead_spans(frames) if drop_dead else []
    kept = drop_spans(frames, dead)
    grids = make_grids(kept, out_dir / "grids", prefix="coarse")
    return {"video": str(video), "duration": probe_duration(video), "frames_cut": len(frames), "frames_kept": len(kept),
            "dead_spans": dead, "grids": grids}
