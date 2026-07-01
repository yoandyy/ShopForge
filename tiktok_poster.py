"""TikTok Content Posting API integration for ShopForge.

This module only uses the official TikTok Content Posting API. It does not
scrape TikTok, control a browser, or bypass login. Posting requires a TikTok
developer app, an authorized user access token, and the video.publish scope.
"""

import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from config import (
    DEFAULT_TIKTOK_HANDLE,
    TIKTOK_ACCESS_TOKEN,
    TIKTOK_DIRECT_INIT_URL,
    TIKTOK_DRAFT_INIT_URL,
    TIKTOK_POST_MODE,
    TIKTOK_PRIVACY_LEVEL,
)


FINAL_VIDEO_NAME = "final_video.mp4"
POSTING_VIDEO_NAMES = ["posting_video.mp4", FINAL_VIDEO_NAME]


class TikTokPostError(RuntimeError):
    """Raised when a TikTok post cannot be created."""


def auto_post_output_folder(output_dir: Path, mode: str | None = None) -> dict[str, str]:
    """Upload the preferred MP4 from an output folder to TikTok."""
    if not TIKTOK_ACCESS_TOKEN:
        raise TikTokPostError("TIKTOK_ACCESS_TOKEN is not set.")

    video_path = find_posting_video(output_dir)
    if not video_path:
        expected = " or ".join(POSTING_VIDEO_NAMES)
        raise TikTokPostError(f"Missing {expected} in {output_dir}.")

    resolved_mode = normalize_mode(mode)
    caption = build_caption_from_output(output_dir)
    publish_id, upload_url = initialize_publish(video_path, caption, resolved_mode)
    upload_video(upload_url, video_path)

    status = "draft_uploaded" if resolved_mode == "draft" else "posted"
    return {
        "publish_id": publish_id,
        "posted_url": f"https://www.tiktok.com/{DEFAULT_TIKTOK_HANDLE.lstrip('@')}",
        "mode": resolved_mode,
        "status": status,
    }


def find_posting_video(output_dir: Path) -> Path | None:
    """Return the preferred video file for posting."""
    for name in POSTING_VIDEO_NAMES:
        path = output_dir / name
        if path.exists():
            return path
    return None


def build_caption_from_output(output_dir: Path) -> str:
    """Build a TikTok caption from generated caption and hashtag files."""
    caption_path = output_dir / "caption.txt"
    hashtags_path = output_dir / "hashtags.txt"
    caption = caption_path.read_text(encoding="utf-8").strip() if caption_path.exists() else ""
    hashtags = hashtags_path.read_text(encoding="utf-8").strip().replace("\n", " ") if hashtags_path.exists() else ""
    return f"{caption}\n\n{hashtags}".strip()[:2200]


def initialize_publish(video_path: Path, caption: str, mode: str) -> tuple[str, str]:
    """Initialize a TikTok publish flow and return publish_id plus upload_url."""
    video_size = video_path.stat().st_size
    payload = build_init_payload(video_size, caption, mode)
    init_url = TIKTOK_DRAFT_INIT_URL if mode == "draft" else TIKTOK_DIRECT_INIT_URL
    response = post_json(init_url, payload)
    error = response.get("error", {})
    if error.get("code") not in (None, "ok"):
        raise TikTokPostError(f"TikTok init failed: {error.get('code')} {error.get('message')}")

    data = response.get("data", {})
    publish_id = data.get("publish_id")
    upload_url = data.get("upload_url")
    if not publish_id or not upload_url:
        raise TikTokPostError("TikTok init response did not include publish_id and upload_url.")
    return publish_id, upload_url


def build_init_payload(video_size: int, caption: str, mode: str) -> dict[str, object]:
    """Build the init payload for either draft upload or direct post."""
    payload: dict[str, object] = {
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": video_size,
            "chunk_size": video_size,
            "total_chunk_count": 1,
        }
    }
    if mode == "direct":
        payload["post_info"] = {
            "title": caption,
            "privacy_level": TIKTOK_PRIVACY_LEVEL,
            "disable_duet": False,
            "disable_comment": False,
            "disable_stitch": False,
            "video_cover_timestamp_ms": 1000,
            "brand_content_toggle": True,
            "brand_organic_toggle": False,
            "is_aigc": False,
        }
    return payload


def normalize_mode(mode: str | None) -> str:
    """Normalize post mode and reject unsupported values."""
    candidate = (mode or TIKTOK_POST_MODE).strip().lower()
    if candidate not in {"draft", "direct"}:
        raise TikTokPostError("TikTok post mode must be 'draft' or 'direct'.")
    return candidate


def post_json(url: str, payload: dict[str, object]) -> dict[str, object]:
    """Send an authorized JSON request to TikTok."""
    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {TIKTOK_ACCESS_TOKEN}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise TikTokPostError(f"TikTok HTTP error {error.code}: {body}") from error
    except URLError as error:
        raise TikTokPostError(f"TikTok network error: {error.reason}") from error


def upload_video(upload_url: str, video_path: Path) -> None:
    """Upload a small MP4 to TikTok as a single chunk."""
    data = video_path.read_bytes()
    total_size = len(data)
    request = Request(
        upload_url,
        data=data,
        headers={
            "Content-Type": "video/mp4",
            "Content-Length": str(total_size),
            "Content-Range": f"bytes 0-{total_size - 1}/{total_size}",
        },
        method="PUT",
    )
    try:
        with urlopen(request, timeout=120) as response:
            if response.status not in (200, 201, 206):
                raise TikTokPostError(f"TikTok upload returned HTTP {response.status}.")
    except HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise TikTokPostError(f"TikTok upload HTTP error {error.code}: {body}") from error
    except URLError as error:
        raise TikTokPostError(f"TikTok upload network error: {error.reason}") from error
