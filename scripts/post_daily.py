"""
Daily TikTok Publisher for ◆ Pythonist (GitHub Actions + Local).

Picks the next unposted episode in `episodes/`, reads its TikTok metadata from
`episode.json`, posts it via the TikTok Content Posting API v2, and records
the slug in `posted.json`.

Environment variables:
  TIKTOK_ACCESS_TOKEN   OAuth2 user access token (required unless --dry-run)
  MEDIA_BASE_URL        Public base URL hosting `<slug>.mp4` (e.g. GitHub Release
                        or Cloudflare R2 bucket URL). If omitted, falls back to
                        uploading `episodes/<slug>/<slug>.mp4` from disk.
  TIKTOK_MODE           "inbox" (default, sends draft to TikTok inbox; works
                        without public audit) or "direct" (publishes directly).
  TIKTOK_PRIVACY_LEVEL  For direct mode: SELF_ONLY (default), MUTUAL_FOLLOW_FRIENDS,
                        FOLLOWER_OF_CREATOR, or PUBLIC_TO_EVERYONE.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
EPISODES_DIR = ROOT_DIR / "episodes"
POSTED_FILE = ROOT_DIR / "posted.json"

TIKTOK_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
TIKTOK_DIRECT_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
TIKTOK_INBOX_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"


def refresh_access_token(
    client_key: str, client_secret: str, refresh_token: str
) -> tuple[str, str]:
    data = urllib.parse.urlencode(
        {
            "client_key": client_key,
            "client_secret": client_secret,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        TIKTOK_TOKEN_URL,
        data=data,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            res = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Token refresh failed HTTP {exc.code}: {err_body}") from exc
    token = res.get("access_token", "")
    if not token:
        raise RuntimeError(f"Missing access_token in refresh response: {res}")
    new_refresh = res.get("refresh_token") or ""
    return token, new_refresh


def update_github_secret(name: str, value: str) -> None:
    pat = os.environ.get("GH_SECRETS_PAT", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if not pat or not repo or not value:
        print(f"[Auth] Skipping secret update for {name} (missing GH_SECRETS_PAT, GITHUB_REPOSITORY, or value).")
        return

    from nacl import public

    headers = {
        "Authorization": f"Bearer {pat}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "post-daily",
    }
    key_url = f"https://api.github.com/repos/{repo}/actions/secrets/public-key"
    key_req = urllib.request.Request(key_url, method="GET", headers=headers)
    try:
        with urllib.request.urlopen(key_req, timeout=30) as resp:
            key_data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Failed to fetch GitHub public key HTTP {exc.code}: {err_body}") from exc

    pub_key = public.PublicKey(base64.b64decode(key_data["key"]))
    sealed_box = public.SealedBox(pub_key)
    encrypted_value = base64.b64encode(sealed_box.encrypt(value.encode("utf-8"))).decode("utf-8")

    put_url = f"https://api.github.com/repos/{repo}/actions/secrets/{name}"
    put_body = json.dumps({"encrypted_value": encrypted_value, "key_id": key_data["key_id"]}).encode("utf-8")
    put_req = urllib.request.Request(
        put_url,
        data=put_body,
        method="PUT",
        headers={**headers, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(put_req, timeout=30) as resp:
            print(f"[Auth] Updated secret {name} (HTTP {resp.status}).")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Failed to update secret {name} HTTP {exc.code}: {err_body}") from exc


def load_posted() -> dict:
    if POSTED_FILE.exists():
        return json.loads(POSTED_FILE.read_text(encoding="utf-8"))
    return {"posted": []}


def save_posted(data: dict) -> None:
    POSTED_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def find_next_episode(posted_slugs: set[str]) -> tuple[Path, dict] | None:
    if not EPISODES_DIR.exists():
        return None
    for ep_dir in sorted(EPISODES_DIR.iterdir()):
        if not ep_dir.is_dir():
            continue
        spec_path = ep_dir / "episode.json"
        if not spec_path.exists():
            continue
        slug = ep_dir.name
        if slug in posted_slugs:
            continue
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        if spec.get("tiktok"):
            return ep_dir, spec
    return None


def _api_post(url: str, token: str, payload: dict) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"TikTok API HTTP {exc.code}: {err_body}") from exc


def _upload_mp4_binary(upload_url: str, mp4_path: Path) -> None:
    data = mp4_path.read_bytes()
    size = len(data)
    req = urllib.request.Request(
        upload_url,
        data=data,
        method="PUT",
        headers={
            "Content-Type": "video/mp4",
            "Content-Length": str(size),
            "Content-Range": f"bytes 0-{size - 1}/{size}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            if resp.status not in (200, 201, 204, 206):
                raise RuntimeError(f"Unexpected upload status: {resp.status}")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Upload HTTP {exc.code}: {err_body}") from exc


def narration_engine(slug: str) -> str:
    """Which TTS engine voiced the rendered episode (from its build timeline)."""
    tl = ROOT_DIR / "projects" / slug / "timeline.json"
    if tl.exists():
        try:
            return json.loads(tl.read_text(encoding="utf-8")).get("ttsEngine", "")
        except (OSError, json.JSONDecodeError):
            pass
    return ""


def build_caption(spec: dict) -> str:
    tk = spec["tiktok"]
    title = tk.get("title", "").strip()
    body = tk.get("body", "").strip()
    hashtags = tk.get("hashtags", "").strip()
    if narration_engine(spec.get("slug", "")) == "elevenlabs":
        # ElevenLabs free plan requires attribution
        body = (body + "\n\nVoice: ElevenLabs (elevenlabs.io)").strip()
    parts = [p for p in (title, body, hashtags) if p]
    return "\n\n".join(parts)[:2200]


def write_caption_kit(spec: dict, day: int, mode: str, dry_run: bool) -> Path:
    """Write today's copy-paste caption kit (caption_today.md) and the Actions job summary.

    Inbox-mode drafts arrive in TikTok WITHOUT a caption (the API does not accept one),
    so the workflow posts this kit as a GitHub issue for copy-pasting on the phone.
    """
    tk = spec["tiktok"]
    m = __import__("re").match(r"law-(\d+)", spec["slug"])
    law = int(m.group(1)) if m else None
    status = "DRY RUN - not sent to TikTok" if dry_run else (
        "Video is waiting in your TikTok inbox: open TikTok -> notifications/drafts, then paste the caption below."
        if mode != "direct" else "Posted directly to TikTok with this caption.")
    md = (
        f"## Day {day} - Law {law}: {tk.get('title', '').strip()}\n\n"
        f"**{status}**\n\n"
        f"### 1. Caption (copy everything in the box)\n\n```text\n{build_caption(spec)}\n```\n\n"
        f"### 2. Pinned comment (post it, then pin it)\n\n```text\n{tk.get('pinnedComment', '').strip()}\n```\n\n"
        f"Close this issue once the video is published.\n"
    )
    out = ROOT_DIR / "caption_today.md"
    out.write_text(md, encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(md)
    return out


def publish_episode(
    ep_dir: Path,
    spec: dict,
    *,
    token: str,
    media_base_url: str,
    mode: str,
    privacy_level: str,
    dry_run: bool,
) -> dict:
    slug = ep_dir.name
    local_mp4 = ep_dir / f"{slug}.mp4"
    caption = build_caption(spec)

    if media_base_url and os.environ.get("TIKTOK_USE_PULL_URL", "").lower() == "true":
        video_url = f"{media_base_url.rstrip('/')}/{slug}.mp4"
        source_info: dict = {"source": "PULL_FROM_URL", "video_url": video_url}
    else:
        if not local_mp4.exists() and media_base_url:
            video_url = f"{media_base_url.rstrip('/')}/{slug}.mp4"
            if dry_run:
                print(f"[Dry Run] Would download {video_url} and upload via FILE_UPLOAD")
                source_info = {"source": "FILE_UPLOAD", "video_url": video_url}
            else:
                print(f"[Download] Fetching {video_url} ...")
                local_mp4.parent.mkdir(parents=True, exist_ok=True)
                urllib.request.urlretrieve(video_url, local_mp4)
        if local_mp4.exists():
            size = local_mp4.stat().st_size
            source_info = {
                "source": "FILE_UPLOAD",
                "video_size": size,
                "chunk_size": size,
                "total_chunk_count": 1,
            }
        elif not dry_run:
            raise FileNotFoundError(
                f"No MP4 found at {local_mp4} and MEDIA_BASE_URL is not set."
            )

    endpoint = TIKTOK_DIRECT_INIT_URL if mode == "direct" else TIKTOK_INBOX_INIT_URL
    payload: dict = {"source_info": source_info}
    if mode == "direct":
        payload["post_info"] = {
            "title": caption[:2200],
            "privacy_level": privacy_level,
            "disable_duet": False,
            "disable_comment": False,
            "disable_stitch": False,
        }

    print(f"[Queue] Next episode: {slug}")
    print(f"[Mode]  {mode} ({source_info['source']})")
    print(f"[Title] {spec['tiktok']['title']}")

    if dry_run:
        print("[Dry Run] Skipping TikTok API call and posted.json update.")
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return {"dry_run": True, "slug": slug}

    if not token:
        raise RuntimeError("TIKTOK_ACCESS_TOKEN environment variable is required.")

    resp = _api_post(endpoint, token, payload)
    err = resp.get("error", {})
    if err.get("code") and err["code"] != "ok":
        raise RuntimeError(f"TikTok API error: {resp}")

    data = resp.get("data", {})
    if source_info["source"] == "FILE_UPLOAD":
        upload_url = data.get("upload_url")
        if not upload_url:
            raise RuntimeError(f"Missing upload_url in TikTok response: {resp}")
        print(f"[Upload] Uploading {local_mp4.name} ({local_mp4.stat().st_size} bytes)...")
        _upload_mp4_binary(upload_url, local_mp4)

    return {
        "slug": slug,
        "publish_id": data.get("publish_id", ""),
        "mode": mode,
        "posted_at": datetime.now(timezone.utc).isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Post next unposted episode to TikTok")
    parser.add_argument("--dry-run", action="store_true", help="Preview next episode without posting")
    parser.add_argument("--next", action="store_true", help="Print the next unposted episode slug and exit")
    args = parser.parse_args()

    posted_data = load_posted()
    posted_slugs = {item["slug"] for item in posted_data.get("posted", [])}

    nxt = find_next_episode(posted_slugs)
    if args.next:
        print(nxt[0].name if nxt else "")
        return
    if nxt is None:
        print("[Queue] All episodes have already been posted!")
        return

    ep_dir, spec = nxt
    token = os.environ.get("TIKTOK_ACCESS_TOKEN", "").strip()
    client_key = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
    client_secret = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip()

    if not args.dry_run and client_key and client_secret and refresh_token:
        print("[Auth] Refreshing TikTok access token via refresh_token...")
        token, new_refresh = refresh_access_token(client_key, client_secret, refresh_token)
        if new_refresh and new_refresh != refresh_token:
            update_github_secret("TIKTOK_REFRESH_TOKEN", new_refresh)

    mode = os.environ.get("TIKTOK_MODE", "direct").strip().lower()
    day = len(posted_data.get("posted", [])) + 1
    kit = write_caption_kit(spec, day, mode, args.dry_run)
    print(f"[Caption] Copy-paste kit written to {kit.name}")

    result = publish_episode(
        ep_dir,
        spec,
        token=token,
        media_base_url=os.environ.get("MEDIA_BASE_URL", "").strip(),
        mode=mode,
        privacy_level=os.environ.get("TIKTOK_PRIVACY_LEVEL", "PUBLIC_TO_EVERYONE").strip(),
        dry_run=args.dry_run,
    )

    if not args.dry_run:
        posted_data.setdefault("posted", []).append(result)
        save_posted(posted_data)
        print(f"[Done] Recorded {result['slug']} in posted.json (publish_id={result.get('publish_id')})")


if __name__ == "__main__":
    main()
