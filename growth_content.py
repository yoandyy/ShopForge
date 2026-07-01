"""Turn growth calendar rows into ready-to-post daily content packs."""

from __future__ import annotations

import csv
from pathlib import Path

from captions import build_hashtags
from config import OUTPUTS_DIR
from product_input import ProductInput, create_product_input, make_product_slug


GROWTH_OUTPUT_DIR = OUTPUTS_DIR / "growth"


def build_growth_day(day_label: str, tracker_rows: list[dict[str, str]]) -> Path:
    """Create a folder with ready-to-post text assets for one growth day."""
    calendar_rows = read_growth_calendar()
    day_rows = [row for row in calendar_rows if row.get("day") == day_label]
    if not day_rows:
        raise ValueError(f"No growth calendar rows found for {day_label}.")

    tracker_lookup = build_tracker_lookup(tracker_rows)
    day_slug = day_label.lower().replace(" ", "_")
    day_dir = GROWTH_OUTPUT_DIR / day_slug
    day_dir.mkdir(parents=True, exist_ok=True)

    summary_lines = [f"ShopForge Growth Content {day_label}", ""]
    for row in day_rows:
        product_name = row.get("product", "")
        product_row = tracker_lookup.get(product_name)
        if not product_row:
            raise ValueError(f"No tracker row found for growth product: {product_name}")

        product = product_from_tracker_row(product_row)
        post_dir = day_dir / f"{row.get('post_slot', 'post').lower().replace(' ', '_')}-{make_product_slug(product.name)}"
        post_dir.mkdir(parents=True, exist_ok=True)

        script = build_growth_script(product, row)
        caption = build_growth_caption(product, row)
        hashtags = build_hashtags(product)
        checklist = build_growth_checklist(row)

        (post_dir / "hook.txt").write_text(f"{row.get('hook', '').strip()}\n", encoding="utf-8")
        (post_dir / "script.txt").write_text(script, encoding="utf-8")
        (post_dir / "caption.txt").write_text(caption, encoding="utf-8")
        (post_dir / "hashtags.txt").write_text("\n".join(hashtags) + "\n", encoding="utf-8")
        (post_dir / "shot_pattern.txt").write_text(f"{row.get('shot_pattern', '').strip()}\n", encoding="utf-8")
        (post_dir / "post_checklist.txt").write_text(checklist, encoding="utf-8")

        summary_lines.extend(
            [
                f"{row.get('post_slot', 'Post')} - {product.name}",
                f"Angle: {row.get('content_angle', '-')}",
                f"Folder: {post_dir}",
                "",
            ]
        )

    (day_dir / "day_summary.txt").write_text("\n".join(summary_lines), encoding="utf-8")
    return day_dir


def read_growth_calendar() -> list[dict[str, str]]:
    """Read the generated growth calendar CSV."""
    calendar_path = GROWTH_OUTPUT_DIR / "content_calendar.csv"
    if not calendar_path.exists():
        raise ValueError("Growth calendar not found. Run --growth-system first.")
    with calendar_path.open("r", newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def build_tracker_lookup(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    """Map product name to the newest matching tracker row."""
    lookup: dict[str, dict[str, str]] = {}
    for row in rows:
        product_name = row.get("product", "").strip()
        if product_name:
            lookup[product_name] = row
    return lookup


def product_from_tracker_row(row: dict[str, str]) -> ProductInput:
    """Convert a tracker row back into product input form."""
    return create_product_input(
        name=row.get("product", ""),
        url=row.get("posted_url", "") or infer_reference_url(row),
        audience=row.get("audience", ""),
        angle=row.get("angle", ""),
        category=row.get("category", ""),
        price=row.get("price", ""),
        commission_rate=row.get("commission_rate", ""),
    )


def infer_reference_url(row: dict[str, str]) -> str:
    """Use the best available stored link for copy generation."""
    return row.get("canva_view_url", "") or row.get("canva_edit_url", "") or "https://www.tiktok.com/@shopforgefinds"


def build_growth_script(product: ProductInput, calendar_row: dict[str, str]) -> str:
    """Create a short TikTok-style script for a daily growth slot."""
    hook = calendar_row.get("hook", "").strip()
    angle_name = calendar_row.get("content_angle", "").strip()
    benefit = product.key_benefit or product.angle
    price_line = f"It is showing around {product.price} right now." if product.price else "Check the listing for the current price."

    return (
        f"Hook:\n{hook}\n\n"
        f"Body:\n"
        f"Today this is a {angle_name.lower()} post for {product.name}. "
        f"If you are {product.audience}, the main reason it stands out is {benefit}. "
        f"{price_line} Keep the visual moving, show the product early, and end by telling viewers to check the product details.\n\n"
        f"Close:\n"
        "Follow @shopforgefinds for more product finds before you buy.\n"
    )


def build_growth_caption(product: ProductInput, calendar_row: dict[str, str]) -> str:
    """Create a caption for a growth-first post."""
    hook = calendar_row.get("hook", "").strip()
    return (
        f"{hook} "
        f"{product.name} is one I would put in front of {product.audience}. "
        "Follow @shopforgefinds for more product breakdowns."
    ).strip()


def build_growth_checklist(calendar_row: dict[str, str]) -> str:
    """Create a quick recording checklist for the daily post."""
    return "\n".join(
        [
            f"Content angle: {calendar_row.get('content_angle', '-')}",
            f"Hook: {calendar_row.get('hook', '-')}",
            f"Shot pattern: {calendar_row.get('shot_pattern', '-')}",
            "",
            "[ ] Hook is spoken or shown in first 2 seconds",
            "[ ] Product visual appears immediately",
            "[ ] Text overlay is easy to scan",
            "[ ] End screen tells viewer to follow @shopforgefinds",
        ]
    ) + "\n"
