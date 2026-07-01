"""Follower growth planning helpers for ShopForge.

This module turns existing product drafts into a simple 30-day TikTok growth
system focused on reaching early follower milestones.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from config import OUTPUTS_DIR


GROWTH_DIR = OUTPUTS_DIR / "growth"
DEFAULT_GROWTH_DAYS = 30
DEFAULT_POSTS_PER_DAY = 3


@dataclass(frozen=True)
class GrowthIdea:
    """One repeatable content angle for a product."""

    angle_name: str
    hook_template: str
    shot_pattern: str


GROWTH_IDEAS = [
    GrowthIdea(
        angle_name="Problem/Solution",
        hook_template="If you hate {pain_point}, this {product_name} might fix it.",
        shot_pattern="Problem visual -> product reveal -> benefit bullets -> CTA",
    ),
    GrowthIdea(
        angle_name="Worth It?",
        hook_template="Is {product_name} actually worth it for {audience}?",
        shot_pattern="Fast intro -> key feature -> proof -> verdict",
    ),
    GrowthIdea(
        angle_name="3 Things",
        hook_template="3 things to know before you buy {product_name}.",
        shot_pattern="Hook -> point 1 -> point 2 -> point 3 -> CTA",
    ),
    GrowthIdea(
        angle_name="Before/After",
        hook_template="Before you buy another {category} product, look at this.",
        shot_pattern="Before state -> reveal -> after/result -> CTA",
    ),
    GrowthIdea(
        angle_name="Scroll Stopper",
        hook_template="Stop scrolling if you want {angle}.",
        shot_pattern="Big claim -> product visual -> fast explanation -> CTA",
    ),
    GrowthIdea(
        angle_name="Comparison",
        hook_template="This is what stands out about {product_name} vs typical options.",
        shot_pattern="Open with comparison -> product detail -> who it fits -> CTA",
    ),
]


def build_growth_system(
    tracker_rows: list[dict[str, str]],
    start_date: date | None = None,
    days: int = DEFAULT_GROWTH_DAYS,
    posts_per_day: int = DEFAULT_POSTS_PER_DAY,
) -> list[Path]:
    """Create the 30-day growth files inside outputs/growth/."""
    GROWTH_DIR.mkdir(parents=True, exist_ok=True)
    plan_date = start_date or date.today()
    products = select_growth_products(tracker_rows)

    plan_path = GROWTH_DIR / "growth_plan.txt"
    hooks_path = GROWTH_DIR / "hook_bank.txt"
    calendar_path = GROWTH_DIR / "content_calendar.csv"
    tracker_path = GROWTH_DIR / "daily_tracker.csv"

    plan_path.write_text(
        build_growth_plan_text(products, days=days, posts_per_day=posts_per_day),
        encoding="utf-8",
    )
    hooks_path.write_text(build_hook_bank_text(products), encoding="utf-8")
    write_calendar_csv(calendar_path, products, start_date=plan_date, days=days, posts_per_day=posts_per_day)
    write_daily_tracker_csv(tracker_path, start_date=plan_date, days=days)

    return [plan_path, hooks_path, calendar_path, tracker_path]


def select_growth_products(tracker_rows: list[dict[str, str]], limit: int = 6) -> list[dict[str, str]]:
    """Choose the best existing products for repeat posting angles."""
    usable_rows = [row for row in tracker_rows if row.get("product") and row.get("output_dir")]
    usable_rows.sort(key=lambda row: parse_profit_score(row.get("profit_score", "")), reverse=True)

    selected: list[dict[str, str]] = []
    seen_products: set[str] = set()
    for row in usable_rows:
        product_name = row.get("product", "").strip()
        if not product_name or product_name in seen_products:
            continue
        selected.append(row)
        seen_products.add(product_name)
        if len(selected) >= limit:
            break

    if selected:
        return selected

    return [
        {
            "product": "Demo Product",
            "category": "lifestyle",
            "audience": "impulse shoppers",
            "angle": "finding products worth showing on TikTok",
            "price": "$25",
            "profit_score": "$0.00",
            "output_dir": str(OUTPUTS_DIR / "demo-product"),
        }
    ]


def build_growth_plan_text(products: list[dict[str, str]], days: int, posts_per_day: int) -> str:
    """Create a plain-English growth plan file."""
    top_products = ", ".join(product.get("product", "-") for product in products[:4])
    lines = [
        "ShopForge Follower Growth Plan",
        "",
        "Goal:",
        "Reach the first 1,000 TikTok followers by posting consistent product-first content.",
        "",
        "Operating cadence:",
        f"- Days: {days}",
        f"- Posts per day: {posts_per_day}",
        f"- Weekly target: {posts_per_day * 7} posts",
        "- Focus: repeat winners, not random niche hopping",
        "",
        "Current priority products:",
        top_products,
        "",
        "Content rules:",
        "- Hook in the first 2 seconds",
        "- One product, one angle, one promise",
        "- Show the result before the explanation",
        "- Repost the same winner with new hooks and new openings",
        "- Keep a human, review-style tone instead of hard-selling",
        "",
        "Weekly rhythm:",
        "- Days 1-7: test broad hooks on top products",
        "- Days 8-14: double down on the best watch-time angles",
        "- Days 15-21: remix the top 3 performers with new openings",
        "- Days 22-30: push strongest products daily and track follows per post",
        "",
        "Primary KPI:",
        "- Followers gained",
        "- Secondary: views, average watch quality, profile visits",
        "",
        "Next move inside TikTok:",
        "- Pin the best-performing post",
        "- Keep the profile focused on product finds only",
        "- Post daily even if a video underperforms",
        "",
    ]
    return "\n".join(lines)


def build_hook_bank_text(products: list[dict[str, str]]) -> str:
    """Build a reusable hook bank from existing products."""
    lines = ["ShopForge Hook Bank", ""]
    for product in products:
        lines.append(product.get("product", "Product"))
        lines.append("-" * len(lines[-1]))
        for idea in GROWTH_IDEAS:
            lines.append(render_hook(idea.hook_template, product))
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def write_calendar_csv(
    path: Path,
    products: list[dict[str, str]],
    start_date: date,
    days: int,
    posts_per_day: int,
) -> None:
    """Write a 30-day content calendar with repeatable post slots."""
    fieldnames = [
        "date",
        "day",
        "post_slot",
        "product",
        "content_angle",
        "hook",
        "shot_pattern",
        "status",
    ]

    rows = []
    for day_index in range(days):
        current_date = start_date + timedelta(days=day_index)
        for slot in range(posts_per_day):
            product = products[(day_index * posts_per_day + slot) % len(products)]
            idea = GROWTH_IDEAS[(day_index + slot) % len(GROWTH_IDEAS)]
            rows.append(
                {
                    "date": current_date.isoformat(),
                    "day": f"Day {day_index + 1}",
                    "post_slot": f"Post {slot + 1}",
                    "product": product.get("product", ""),
                    "content_angle": idea.angle_name,
                    "hook": render_hook(idea.hook_template, product),
                    "shot_pattern": idea.shot_pattern,
                    "status": "planned",
                }
            )

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_daily_tracker_csv(path: Path, start_date: date, days: int) -> None:
    """Write a simple daily scorecard for follower growth."""
    fieldnames = [
        "date",
        "followers_start",
        "followers_end",
        "videos_posted",
        "best_video",
        "best_views",
        "notes",
    ]
    rows = [
        {
            "date": (start_date + timedelta(days=day_index)).isoformat(),
            "followers_start": "",
            "followers_end": "",
            "videos_posted": "",
            "best_video": "",
            "best_views": "",
            "notes": "",
        }
        for day_index in range(days)
    ]

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def render_hook(template: str, product: dict[str, str]) -> str:
    """Fill a hook template with row data and safe fallbacks."""
    data = {
        "product_name": product.get("product", "this product"),
        "audience": product.get("audience", "shoppers"),
        "angle": product.get("angle", "a better product angle"),
        "category": product.get("category", "everyday"),
        "pain_point": product.get("angle", "the usual hassle"),
    }
    return template.format(**data)


def parse_profit_score(value: str) -> float:
    """Parse currency strings into sortable floats."""
    if not value:
        return 0.0
    try:
        return float(value.replace("$", "").replace(",", ""))
    except ValueError:
        return 0.0
