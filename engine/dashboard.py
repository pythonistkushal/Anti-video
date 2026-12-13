"""Local web dashboard:  python -m engine.dashboard   ->  http://127.0.0.1:8765

Browse all episodes, watch rendered MP4s, preview frames in any theme,
launch renders with a live log, check the TikTok queue, and run the doctor.
Standard library only; binds to localhost.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from . import doctor
from .config import ROOT_DIR, load_config, load_posted, save_config
from .themes import THEME_LABELS, THEMES
from .toolchain import hyperframes_command

UI_FILE = Path(__file__).with_name("dashboard.html")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,120}$")


# --------------------------------------------------------------------------- data

def _episode_dirs(cfg: dict) -> list[Path]:
    base = Path(cfg["episodesDir"])
    return sorted(d for d in base.iterdir() if (d / "episode.json").exists()) if base.exists() else []


def list_episodes() -> dict:
    cfg = load_config()
    posted = {p["slug"]: p for p in load_posted().get("posted", [])}
    proj = Path(cfg["projectsDir"])
    items = []
    next_up = None
    for ep in _episode_dirs(cfg):
        slug = ep.name
        try:
            spec = json.loads((ep / "episode.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        mp4 = ep / f"{slug}.mp4"
        tl = proj / slug / "timeline.json"
        duration = None
        if tl.exists():
            try:
                duration = json.loads(tl.read_text(encoding="utf-8")).get("totalDuration")
            except (OSError, json.JSONDecodeError):
                pass
        m = re.match(r"law-(\d+)", slug)
        item = {
            "slug": slug,
            "title": spec.get("title", slug),
            "law": int(m.group(1)) if m else None,
            "theme": spec.get("theme") or cfg["theme"],
            "scenes": len(spec.get("scenes", [])),
            "hasMp4": mp4.exists(),
            "mp4Size": mp4.stat().st_size if mp4.exists() else 0,
            "mp4Mtime": mp4.stat().st_mtime if mp4.exists() else 0,
            "hasTimeline": tl.exists(),
            "duration": duration,
            "posted": slug in posted,
            "postedAt": posted.get(slug, {}).get("posted_at"),
            "tiktokTitle": (spec.get("tiktok") or {}).get("title", ""),
        }
        if not item["posted"] and spec.get("tiktok") and next_up is None:
            next_up = slug
        items.append(item)
    return {"episodes": items, "nextUp": next_up}


def read_caption(slug: str) -> str:
    cfg = load_config()
    p = Path(cfg["episodesDir"]) / slug / "tiktok-caption.txt"
    return p.read_text(encoding="utf-8") if p.exists() else ""


# --------------------------------------------------------------------------- jobs

class Job:
    """One background engine process at a time, with captured log."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.proc: subprocess.Popen | None = None
        self.state = "idle"
        self.label = ""
        self.slug = ""
        self.kind = ""
        self.log: list[str] = []
        self.started = 0.0
        self.ended = 0.0
        self.result: dict = {}

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "state": self.state, "label": self.label, "slug": self.slug, "kind": self.kind,
                "log": self.log[-400:], "started": self.started, "ended": self.ended,
                "elapsed": round((self.ended or time.time()) - self.started, 1) if self.started else 0,
                "result": self.result,
            }

    def start(self, label: str, slug: str, kind: str, steps: list[list[str]], on_done=None) -> bool:
        with self.lock:
            if self.state == "running":
                return False
            self.state, self.label, self.slug, self.kind = "running", label, slug, kind
            self.log, self.result = [], {}
            self.started, self.ended = time.time(), 0.0
        threading.Thread(target=self._run, args=(steps, on_done), daemon=True).start()
        return True

    def _append(self, line: str) -> None:
        line = line.rstrip("\r\n")
        if not line.strip():
            return
        with self.lock:
            # Collapse streaming progress bars (e.g. "Rendering 42%") into a single updating line
            if self.log and "%" in line and "%" in self.log[-1] and not self.log[-1].startswith("$ "):
                self.log[-1] = line
            else:
                self.log.append(line)

    def _run(self, steps: list[list[str]], on_done) -> None:
        ok = True
        for cmd in steps:
            self._append("$ " + " ".join(cmd))
            try:
                proc = subprocess.Popen(
                    cmd, cwd=str(ROOT_DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace", bufsize=1,
                    env={**__import__("os").environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"},
                )
            except OSError as exc:
                self._append(f"ERROR: {exc}")
                ok = False
                break
            with self.lock:
                self.proc = proc
            assert proc.stdout is not None
            for line in proc.stdout:
                self._append(line)
            code = proc.wait()
            with self.lock:
                self.proc = None
                cancelled = self.state == "cancelled"
            if cancelled:
                self._append("Cancelled.")
                ok = False
                break
            if code != 0:
                self._append(f"Process exited with code {code}")
                ok = False
                break
        result = {}
        if ok and on_done:
            try:
                result = on_done() or {}
            except Exception as exc:  # noqa: BLE001
                self._append(f"ERROR: {exc}")
                ok = False
        with self.lock:
            if self.state == "running":
                self.state = "done" if ok else "failed"
            self.result = result
            self.ended = time.time()

    def cancel(self) -> bool:
        with self.lock:
            if self.state != "running":
                return False
            self.state = "cancelled"
            proc = self.proc
        if proc and proc.poll() is None:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            else:
                proc.terminate()
        return True


JOB = Job()


def start_render(slug: str, mode: str, theme: str | None, no_vc: bool) -> tuple[bool, str]:
    cmd = [sys.executable, "-m", "engine.render", f"episodes/{slug}/episode.json"]
    if mode == "restyle":
        cmd.append("--html-only")
    elif mode == "build":
        cmd.append("--no-render")
    if theme:
        cmd += ["--theme", theme]
    if no_vc:
        cmd.append("--no-vc")
    labels = {"full": "Full render", "restyle": "Restyle render", "build": "Build (no MP4)"}
    ok = JOB.start(f"{labels.get(mode, mode)} - {slug}", slug, "render", [cmd])
    return ok, "started" if ok else "Another job is already running"


def start_preview(slug: str, theme: str | None) -> tuple[bool, str]:
    hf, desc = hyperframes_command()
    if not hf:
        return False, desc
    cfg = load_config()
    proj = Path(cfg["projectsDir"]) / slug
    if not (proj / "timeline.json").exists():
        return False, "No timeline yet - run a Full render first"
    timeline = json.loads((proj / "timeline.json").read_text(encoding="utf-8"))
    times = []
    for sc in timeline.get("scenes", []):
        times.append(round(sc["start"] + min(sc["duration"] * 0.55, sc["duration"] - 0.2), 2))
    out_dir = proj / ".preview"
    build = [sys.executable, "-m", "engine.render", f"episodes/{slug}/episode.json", "--html-only", "--no-render"]
    if theme:
        build += ["--theme", theme]
    snap = hf + ["snapshot", str(proj), "--at", ",".join(str(t) for t in times), "--no-end", "-o", str(out_dir)]

    def done() -> dict:
        frames = sorted(p.name for p in out_dir.glob("frame-*.png"))
        return {"frames": [f"/preview/{slug}/{f}?t={int(time.time())}" for f in frames], "times": times}

    ok = JOB.start(f"Preview frames - {slug}", slug, "preview", [build, snap], on_done=done)
    return ok, "started" if ok else "Another job is already running"


# --------------------------------------------------------------------------- http

class Handler(BaseHTTPRequestHandler):
    server_version = "PythonistDashboard/1.0"

    def log_message(self, fmt, *args):  # quiet
        pass

    # -- helpers
    def _json(self, data, status: int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def _file(self, path: Path, ctype: str | None = None) -> None:
        if not path.exists() or not path.is_file():
            self._json({"error": "not found"}, 404)
            return
        size = path.stat().st_size
        ctype = ctype or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        status = 200
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng)
            if m:
                if m.group(1):
                    start = int(m.group(1))
                    if m.group(2):
                        end = min(int(m.group(2)), size - 1)
                elif m.group(2):
                    start = max(0, size - int(m.group(2)))
                status = 206
        if start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-cache")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with path.open("rb") as fh:
                fh.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fh.read(min(1 << 20, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass

    @staticmethod
    def _valid_slug(slug: str) -> bool:
        if not SLUG_RE.match(slug):
            return False
        cfg = load_config()
        return (Path(cfg["episodesDir"]) / slug / "episode.json").exists()

    # -- routes
    def do_GET(self) -> None:  # noqa: N802
        path = unquote(urlparse(self.path).path)
        if path in ("/", "/index.html"):
            self._file(UI_FILE, "text/html; charset=utf-8")
        elif path == "/api/episodes":
            self._json(list_episodes())
        elif path == "/api/job":
            self._json(JOB.snapshot())
        elif path == "/api/doctor":
            self._json(doctor.collect())
        elif path == "/api/settings":
            cfg = load_config()
            self._json({
                "themes": [{"id": k, "label": THEME_LABELS.get(k, k), "accent": THEMES[k]["accent"],
                            "bg": THEMES[k]["dark_bg"], "ivory": THEMES[k]["ivory"]} for k in THEMES],
                "theme": cfg["theme"], "themeOverride": cfg.get("themeOverride", ""),
                "progressBar": bool(cfg.get("progressBar", True)), "ttsEngine": cfg["ttsEngine"],
                "brand": cfg["brand"],
            })
        elif path.startswith("/api/caption/"):
            slug = path.rsplit("/", 1)[-1]
            if not self._valid_slug(slug):
                return self._json({"error": "unknown episode"}, 404)
            prev = Path(load_config()["projectsDir"]) / slug / ".preview"
            frames = sorted(prev.glob("frame-*.png")) if prev.exists() else []
            self._json({
                "caption": read_caption(slug),
                "frames": [f"/preview/{slug}/{f.name}?t={int(f.stat().st_mtime)}" for f in frames],
                "times": [float(re.search(r"at-([\d.]+)s", f.name).group(1)) if re.search(r"at-([\d.]+)s", f.name) else None for f in frames],
            })
        elif path.startswith("/media/"):
            slug = path[len("/media/"):].removesuffix(".mp4")
            if not self._valid_slug(slug):
                return self._json({"error": "unknown episode"}, 404)
            self._file(Path(load_config()["episodesDir"]) / slug / f"{slug}.mp4", "video/mp4")
        elif path.startswith("/preview/"):
            parts = path.split("/")
            if len(parts) != 4 or not self._valid_slug(parts[2]) or not re.match(r"^frame-[\w.-]+\.png$", parts[3]):
                return self._json({"error": "not found"}, 404)
            self._file(Path(load_config()["projectsDir"]) / parts[2] / ".preview" / parts[3], "image/png")
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        body = self._body()
        theme = body.get("theme") or None
        if theme and theme not in THEMES:
            return self._json({"ok": False, "message": "unknown theme"}, 400)
        if path == "/api/render":
            slug = str(body.get("slug", ""))
            mode = body.get("mode", "full")
            if not self._valid_slug(slug) or mode not in ("full", "restyle", "build"):
                return self._json({"ok": False, "message": "bad request"}, 400)
            ok, msg = start_render(slug, mode, theme, bool(body.get("noVc")))
            self._json({"ok": ok, "message": msg}, 200 if ok else 409)
        elif path == "/api/preview":
            slug = str(body.get("slug", ""))
            if not self._valid_slug(slug):
                return self._json({"ok": False, "message": "bad request"}, 400)
            ok, msg = start_preview(slug, theme)
            self._json({"ok": ok, "message": msg}, 200 if ok else 409)
        elif path == "/api/job/cancel":
            self._json({"ok": JOB.cancel()})
        elif path == "/api/settings":
            updates = {}
            if "themeOverride" in body:
                t = body["themeOverride"] or ""
                if t and t not in THEMES:
                    return self._json({"ok": False, "message": "unknown theme"}, 400)
                updates["themeOverride"] = t
            if "progressBar" in body:
                updates["progressBar"] = bool(body["progressBar"])
            if body.get("ttsEngine") in ("chatterbox", "edge", "elevenlabs"):
                updates["ttsEngine"] = body["ttsEngine"]
            if updates:
                save_config(updates)
            self._json({"ok": True, "saved": updates})
        else:
            self._json({"error": "not found"}, 404)


def main() -> None:
    ap = argparse.ArgumentParser(description="Pythonist Reel Engine dashboard")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}"
    print(f"Pythonist dashboard running at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard.")
        JOB.cancel()


if __name__ == "__main__":
    main()
