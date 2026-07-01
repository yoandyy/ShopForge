"""Small JSON API for driving ShopForge from n8n or another orchestrator.

This server keeps the project beginner-friendly by using only the Python
standard library. It binds to localhost by default and can be protected with
an optional bearer token from the environment.
"""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from config import OUTPUTS_DIR, SHOPFORGE_API_HOST, SHOPFORGE_API_PORT, SHOPFORGE_API_TOKEN
from main import build_draft_with_mode, find_row_for_slug
from product_input import create_product_input, make_product_slug, validate_product_input
from tiktok_poster import TikTokPostError, auto_post_output_folder
from tracker import (
    format_campaign_summary,
    format_queue_rows,
    mark_auto_posted_by_slug,
    read_tracker_rows,
    update_status_by_slug,
)


class ShopForgeApiHandler(BaseHTTPRequestHandler):
    """Handle a few small JSON endpoints for workflow automation."""

    server_version = "ShopForgeAPI/0.1"

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler name
        """Serve health checks and light status endpoints."""
        if self.path == "/health":
            self.send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "service": "shopforge-api",
                    "host": SHOPFORGE_API_HOST,
                    "port": SHOPFORGE_API_PORT,
                },
            )
            return

        self.send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found."})

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler name
        """Serve JSON-only POST routes for n8n workflows."""
        if not self.is_authorized():
            self.send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Unauthorized."})
            return

        payload = self.read_json_body()
        if isinstance(payload, dict) and payload.get("_error"):
            self.send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": payload["_error"]})
            return

        routes = {
            "/draft": self.create_draft,
            "/mark-ready": self.mark_ready,
            "/approve": self.approve_draft,
            "/auto-post": self.auto_post,
            "/auto-post-output": self.auto_post_output,
            "/campaign": self.campaign_summary,
            "/queue": self.queue_summary,
            "/next-ready": self.next_ready,
            "/growth-videos": self.growth_videos,
        }
        handler = routes.get(self.path)
        if not handler:
            self.send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found."})
            return

        try:
            response = handler(payload)
        except ValueError as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(error)})
            return
        except TikTokPostError as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(error)})
            return
        except OSError as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(error)})
            return

        self.send_json(HTTPStatus.OK, {"ok": True, **response})

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the default server from being overly chatty in the terminal."""
        return

    def is_authorized(self) -> bool:
        """Allow local calls without auth unless a bearer token is configured."""
        if not SHOPFORGE_API_TOKEN:
            return True

        auth_header = self.headers.get("Authorization", "")
        if auth_header == f"Bearer {SHOPFORGE_API_TOKEN}":
            return True

        api_key_header = self.headers.get("X-ShopForge-Token", "")
        return api_key_header == SHOPFORGE_API_TOKEN

    def read_json_body(self) -> dict[str, Any]:
        """Read one JSON request body and return a dict."""
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length) if content_length else b"{}"
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError:
            return {"_error": "Request body must be valid JSON."}
        if not isinstance(payload, dict):
            return {"_error": "Request body must be a JSON object."}
        return payload

    def send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        """Return a JSON response with a compact body."""
        data = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def create_draft(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Build one draft package from JSON input."""
        product = create_product_input(
            name=string_value(payload, "name"),
            url=string_value(payload, "url"),
            audience=string_value(payload, "audience"),
            angle=string_value(payload, "angle"),
            category=string_value(payload, "category"),
            price=string_value(payload, "price"),
            commission_rate=string_value(payload, "commission_rate"),
            estimated_views=string_value(payload, "estimated_views"),
            estimated_ctr=string_value(payload, "estimated_ctr"),
            estimated_conversion_rate=string_value(payload, "estimated_conversion_rate"),
            product_image=string_value(payload, "product_image"),
            key_benefit=string_value(payload, "key_benefit"),
            pain_point=string_value(payload, "pain_point"),
            proof=string_value(payload, "proof"),
            cta=string_value(payload, "cta"),
        )
        errors = validate_product_input(product)
        if errors:
            raise ValueError(" ".join(errors))

        use_ai = bool_value(payload.get("use_ai", False))
        output_dir = build_draft_with_mode(product, use_ai=use_ai)
        product_slug = make_product_slug(product.name)
        return {
            "product": product.name,
            "product_slug": product_slug,
            "status": "ai_draft_created" if use_ai else "draft_created",
            "output_dir": str(output_dir),
        }

    def mark_ready(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Move the newest matching product row to ready_to_post."""
        product_slug = require_slug(payload)
        row = update_status_by_slug(product_slug, "ready_to_post")
        return {
            "product": row.get("product", product_slug),
            "product_slug": product_slug,
            "status": row.get("status", ""),
            "output_dir": row.get("output_dir", ""),
        }

    def approve_draft(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Approve the newest matching product row."""
        product_slug = require_slug(payload)
        row = update_status_by_slug(product_slug, "approved")
        return {
            "product": row.get("product", product_slug),
            "product_slug": product_slug,
            "status": row.get("status", ""),
            "output_dir": row.get("output_dir", ""),
        }

    def auto_post(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Post the newest matching product row through the official TikTok API."""
        product_slug = require_slug(payload)
        row = find_row_for_slug(product_slug)
        output_dir = Path(row.get("output_dir", ""))
        mode = string_value(payload, "post_mode")
        result = auto_post_output_folder(output_dir, mode=mode or None)
        posted_row = mark_auto_posted_by_slug(
            product_slug,
            posted_url=result["posted_url"],
            publish_id=result["publish_id"],
        )
        if result.get("status") == "draft_uploaded":
            posted_row = update_status_by_slug(product_slug, "draft_uploaded")
        return {
            "product": posted_row.get("product", product_slug),
            "product_slug": product_slug,
            "status": posted_row.get("status", ""),
            "posted_url": posted_row.get("posted_url", ""),
            "publish_id": posted_row.get("tiktok_publish_id", ""),
            "post_mode": result.get("mode", ""),
        }

    def auto_post_output(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Post a specific output folder, including growth mini-series folders."""
        output_dir = resolve_output_dir(payload)
        mode = string_value(payload, "post_mode")
        result = auto_post_output_folder(output_dir, mode=mode or None)
        tracker_updated = False

        try:
            product_slug = output_dir.name
            posted_row = mark_auto_posted_by_slug(
                product_slug,
                posted_url=result["posted_url"],
                publish_id=result["publish_id"],
            )
            tracker_updated = True
            product_name = posted_row.get("product", product_slug)
        except ValueError:
            product_name = output_dir.name

        return {
            "product": product_name,
            "product_slug": output_dir.name,
            "output_dir": str(output_dir),
            "posted_url": result["posted_url"],
            "publish_id": result["publish_id"],
            "tracker_updated": tracker_updated,
            "post_mode": result.get("mode", ""),
            "status": result.get("status", ""),
        }

    def campaign_summary(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Return one campaign summary block for dashboards or notifications."""
        product_slug = require_slug(payload)
        return {"product_slug": product_slug, "summary": format_campaign_summary(product_slug)}

    def queue_summary(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Return the current ready-to-post queue as plain text."""
        limit_value = payload.get("limit", 3)
        try:
            limit = int(limit_value)
        except (TypeError, ValueError) as error:
            raise ValueError("limit must be a whole number.") from error
        return {"summary": format_queue_rows(read_tracker_rows(), limit=limit)}

    def next_ready(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Return the highest-ranked ready-to-post draft for scheduled flows."""
        rows = read_tracker_rows()
        ready_rows = [row for row in rows if row.get("status") == "ready_to_post"]
        if not ready_rows:
            return {"found": False, "message": "No drafts are ready to post."}

        ready_rows.sort(
            key=lambda row: parse_profit_score_value(row.get("profit_score", "")),
            reverse=True,
        )
        top_row = ready_rows[0]
        product_slug = Path(top_row.get("output_dir", "")).name
        return {
            "found": True,
            "product": top_row.get("product", product_slug),
            "product_slug": product_slug,
            "status": top_row.get("status", ""),
            "profit_score": top_row.get("profit_score", ""),
            "output_dir": top_row.get("output_dir", ""),
            "posted_url": top_row.get("posted_url", ""),
        }

    def growth_videos(self, payload: dict[str, Any]) -> dict[str, Any]:
        """List growth mini-series folders that look ready for posting."""
        growth_root = OUTPUTS_DIR / "growth"
        if not growth_root.exists():
            return {"videos": []}

        videos: list[dict[str, str]] = []
        for child in sorted(growth_root.iterdir()):
            if not child.is_dir():
                continue
            if not (child / "posting_video.mp4").exists():
                continue

            caption = (child / "caption.txt").read_text(encoding="utf-8").strip() if (child / "caption.txt").exists() else ""
            hashtags = (child / "hashtags.txt").read_text(encoding="utf-8").strip().replace("\n", " ") if (child / "hashtags.txt").exists() else ""
            videos.append(
                {
                    "name": child.name,
                    "output_dir": str(child),
                    "caption_preview": caption[:120],
                    "hashtags_preview": hashtags[:120],
                }
            )

        return {"videos": videos}


def string_value(payload: dict[str, Any], key: str) -> str:
    """Return a JSON value as a stripped string."""
    value = payload.get(key, "")
    return "" if value is None else str(value).strip()


def bool_value(value: Any) -> bool:
    """Accept common true-ish values from JSON workflows."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(value)


def require_slug(payload: dict[str, Any]) -> str:
    """Read and validate the product slug field used by most routes."""
    product_slug = string_value(payload, "product_slug")
    if not product_slug:
        raise ValueError("product_slug is required.")
    return product_slug


def resolve_output_dir(payload: dict[str, Any]) -> Path:
    """Resolve an output folder from output_dir or growth_slug input."""
    output_dir = string_value(payload, "output_dir")
    if output_dir:
        path = Path(output_dir)
    else:
        growth_slug = string_value(payload, "growth_slug")
        if not growth_slug:
            raise ValueError("output_dir or growth_slug is required.")
        path = OUTPUTS_DIR / "growth" / growth_slug

    if not path.exists() or not path.is_dir():
        raise ValueError(f"Output folder not found: {path}")
    return path


def parse_profit_score_value(value: str) -> float:
    """Parse score strings for scheduling order, defaulting blanks to zero."""
    if not value:
        return 0.0
    try:
        return float(value.replace("$", "").replace(",", ""))
    except ValueError:
        return 0.0


def run_server() -> None:
    """Start the local ShopForge API server."""
    server = ThreadingHTTPServer((SHOPFORGE_API_HOST, SHOPFORGE_API_PORT), ShopForgeApiHandler)
    print(f"ShopForge API listening on http://{SHOPFORGE_API_HOST}:{SHOPFORGE_API_PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping ShopForge API.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
