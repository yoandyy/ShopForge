"""ShopForge command-line entry point.

This file connects the small MVP modules together:
collect product details, generate a TikTok affiliate draft package,
save the files, and update the tracker.
"""

import argparse
from pathlib import Path
import shutil
from typing import Any
from urllib.parse import urlparse
from urllib.request import urlopen

from ai_generator import generate_ai_script_package
from captions import build_caption, build_hashtags
from config import OUTPUTS_DIR, TIKTOK_ACCESS_TOKEN, TIKTOK_POST_MODE
from growth_content import build_growth_day
from growth_planner import build_growth_system
from profit_ranker import build_profit_note, format_profit_score
from product_input import ProductInput, collect_product_input, create_product_input, load_products_from_csv, make_product_slug, validate_product_input
from script_generator import generate_script_package
from tracker import (
    add_tracker_row,
    format_queue_rows,
    format_ranked_rows,
    format_campaign_summary,
    format_tracker_rows,
    mark_posted_by_slug,
    mark_auto_posted_by_slug,
    read_tracker_rows,
    update_canva_links_by_slug,
    update_metrics_by_slug,
    update_status_by_slug,
)
from tiktok_poster import TikTokPostError, auto_post_output_folder
from trend_video_builder import TrendVideoError, build_canva_brief, build_trend_video
from video_builder import VideoBuildError, build_final_video, build_video_stub

POSTING_VIDEO_NAMES = ["posting_video.mp4", "final_video.mp4"]
from voiceover import VoiceoverError, build_voiceover, create_voiceover_stub


def save_outputs(product_slug: str, package: dict[str, Any]) -> Path:
    """Save the generated content package to outputs/{product_slug}/."""
    product_dir = OUTPUTS_DIR / product_slug
    product_dir.mkdir(parents=True, exist_ok=True)

    hooks = package["hooks"]
    script = package["script"]
    caption = package["caption"]
    hashtags = package["hashtags"]

    hooks_text = "\n".join(f"{index + 1}. {hook}" for index, hook in enumerate(hooks))

    (product_dir / "hooks.txt").write_text(hooks_text, encoding="utf-8")
    (product_dir / "script.txt").write_text(str(script), encoding="utf-8")
    (product_dir / "caption.txt").write_text(str(caption), encoding="utf-8")
    (product_dir / "hashtags.txt").write_text("\n".join(hashtags), encoding="utf-8")
    (product_dir / "package.txt").write_text(
        f"HOOKS\n{hooks_text}\n\nSCRIPT\n{script}\nCAPTION\n{caption}\n\nHASHTAGS\n{chr(10).join(hashtags)}\n",
        encoding="utf-8",
    )
    (product_dir / "review_checklist.txt").write_text(
        "\n".join(
            [
                "ShopForge Draft Review",
                "",
                "[ ] Hook is clear in the first 3 seconds",
                "[ ] Product benefit matches the target audience",
                "[ ] Script sounds natural when read out loud",
                "[ ] Caption includes the product link",
                "[ ] Hashtags fit the product and niche",
                "[ ] No claims need extra proof before posting",
                "[ ] Ready for voiceover",
                "[ ] Ready for video build",
            ]
        ),
        encoding="utf-8",
    )

    return product_dir


def build_draft(product: ProductInput) -> Path:
    """Generate and save one product draft package."""
    return build_draft_with_mode(product, use_ai=False)


def build_draft_with_mode(product: ProductInput, use_ai: bool) -> Path:
    """Generate and save one product draft package with templates or AI."""
    product_slug = make_product_slug(product.name)

    if use_ai:
        package = generate_ai_script_package(product)
    else:
        package = generate_script_package(product)
        package["caption"] = build_caption(product, str(package["script"]))
        package["hashtags"] = build_hashtags(product)

    output_dir = save_outputs(product_slug, package)
    persist_product_image(product.product_image, output_dir)
    (output_dir / "profit_score.txt").write_text(build_profit_note(product), encoding="utf-8")
    create_voiceover_stub(output_dir, str(package["script"]))
    build_video_stub(output_dir)

    status = "ai_draft_created" if use_ai else "draft_created"
    add_tracker_row(product, status=status, output_dir=output_dir, profit_score=format_profit_score(product))
    return output_dir


def parse_args() -> argparse.Namespace:
    """Read optional command-line values for non-interactive runs."""
    parser = argparse.ArgumentParser(description="Create one ShopForge TikTok Shop affiliate draft package.")
    parser.add_argument("--name", help="Product name")
    parser.add_argument("--url", help="Product URL")
    parser.add_argument("--audience", help="Target audience")
    parser.add_argument("--angle", help="Selling angle")
    parser.add_argument("--category", default="", help="Optional product category")
    parser.add_argument("--price", default="", help="Optional price or offer")
    parser.add_argument("--commission-rate", default="", help="Optional commission rate, like 15%%")
    parser.add_argument("--estimated-views", default="", help="Optional estimated video views")
    parser.add_argument("--estimated-ctr", default="", help="Optional estimated click rate, like 2%%")
    parser.add_argument("--estimated-conversion-rate", default="", help="Optional estimated conversion rate, like 3%%")
    parser.add_argument("--product-image", default="", help="Optional product image path for video visuals")
    parser.add_argument("--key-benefit", default="", help="Optional key product benefit")
    parser.add_argument("--pain-point", default="", help="Optional customer pain point")
    parser.add_argument("--proof", default="", help="Optional proof point or product detail")
    parser.add_argument("--cta", default="", help="Optional call to action")
    parser.add_argument("--csv", help="Generate drafts for every product in a CSV file")
    parser.add_argument("--approve", help="Mark the newest tracker row for this product slug as approved")
    parser.add_argument("--auto-post", action="store_true", help="With --approve, immediately try official TikTok API posting")
    parser.add_argument("--auto-post-approved", action="store_true", help="Try official TikTok API posting for approved drafts")
    parser.add_argument("--post-mode", choices=["draft", "direct"], default=TIKTOK_POST_MODE, help="TikTok API mode for auto-posting")
    parser.add_argument("--ready", help="Mark the newest tracker row for this product slug as ready_to_post")
    parser.add_argument("--queue", action="store_true", help="Show ready_to_post drafts ranked by estimated profit")
    parser.add_argument("--queue-limit", type=int, default=3, help="Number of ready_to_post drafts to show")
    parser.add_argument("--campaign", help="Show full campaign summary for a product slug")
    parser.add_argument("--ship-sheet", help="Create a posting sheet for the newest tracker row for this product slug")
    parser.add_argument("--growth-system", action="store_true", help="Create a 30-day follower growth system in outputs/growth")
    parser.add_argument("--growth-day", help="Create ready-to-post content assets for a growth calendar day like 'Day 1'")
    parser.add_argument("--build-trend-voiceover", help="Create a voiceover from script.txt in a growth post folder path")
    parser.add_argument("--build-trend-canva-brief", help="Create a Canva graphics brief for a growth post folder path")
    parser.add_argument("--build-trend-video", help="Create a mini-series trend video from a growth post folder path")
    parser.add_argument("--build-video", help="Create final_video.mp4 for the newest tracker row for this product slug")
    parser.add_argument("--build-voiceover", help="Create voiceover.wav for the newest tracker row for this product slug")
    parser.add_argument("--voice-provider", choices=["auto", "openai", "windows"], default="auto", help="Voiceover provider for --build-voiceover")
    parser.add_argument("--voice-name", default="", help="Optional voice name override like shimmer for OpenAI TTS")
    parser.add_argument("--attach-image", help="Attach a product image to the newest tracker row for this product slug")
    parser.add_argument("--image", default="", help="Image path or URL for --attach-image")
    parser.add_argument("--set-canva", help="Store Canva links for the newest tracker row for this product slug")
    parser.add_argument("--canva-edit-url", default="", help="Canva edit URL for --set-canva")
    parser.add_argument("--canva-view-url", default="", help="Canva view URL for --set-canva")
    parser.add_argument("--mark-posted", help="Mark the newest tracker row for this product slug as posted")
    parser.add_argument("--posted-url", default="", help="TikTok URL for --mark-posted")
    parser.add_argument("--update-metrics", help="Update metrics for the newest tracker row for this product slug")
    parser.add_argument("--views", default="", help="Views for --update-metrics")
    parser.add_argument("--clicks", default="", help="Clicks for --update-metrics")
    parser.add_argument("--sales", default="", help="Sales for --update-metrics")
    parser.add_argument("--commission-earned", default="", help="Commission earned for --update-metrics")
    parser.add_argument("--status", action="store_true", help="Show tracker status rows")
    parser.add_argument("--rank", action="store_true", help="Show product drafts ranked by estimated profit")
    parser.add_argument("--ai", action="store_true", help="Use the OpenAI API instead of the template generator")
    return parser.parse_args()


def product_from_args(args: argparse.Namespace) -> ProductInput | None:
    """Return a product from args when all fields are provided, otherwise None."""
    values = [args.name, args.url, args.audience, args.angle]
    if all(value is None for value in values):
        return None

    product = create_product_input(
        name=args.name or "",
        url=args.url or "",
        audience=args.audience or "",
        angle=args.angle or "",
        category=args.category,
        price=args.price,
        commission_rate=args.commission_rate,
        estimated_views=args.estimated_views,
        estimated_ctr=args.estimated_ctr,
        estimated_conversion_rate=args.estimated_conversion_rate,
        product_image=args.product_image,
        key_benefit=args.key_benefit,
        pain_point=args.pain_point,
        proof=args.proof,
        cta=args.cta,
    )
    errors = validate_product_input(product)
    if errors:
        raise ValueError(" ".join(errors))
    return product


def main() -> None:
    """Run the MVP workflow."""
    args = parse_args()

    if args.status:
        print(format_tracker_rows(read_tracker_rows()))
        return

    if args.rank:
        print(format_ranked_rows(read_tracker_rows()))
        return

    if args.queue:
        print(format_queue_rows(read_tracker_rows(), limit=args.queue_limit))
        return

    if args.campaign:
        try:
            print(format_campaign_summary(args.campaign))
        except ValueError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error
        return

    if args.growth_system:
        growth_paths = build_growth_system(read_tracker_rows())
        print("Created ShopForge growth system:")
        for path in growth_paths:
            print(path)
        return

    if args.growth_day:
        try:
            day_dir = build_growth_day(args.growth_day, read_tracker_rows())
        except ValueError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error
        print(f"Created growth day content: {day_dir}")
        return

    if args.build_trend_voiceover:
        try:
            voiceover_path = build_voiceover(
                Path(args.build_trend_voiceover),
                provider=args.voice_provider,
                voice_name=args.voice_name,
            )
        except VoiceoverError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error
        print(f"Built trend voiceover: {voiceover_path}")
        return

    if args.build_trend_canva_brief:
        try:
            brief_path = build_canva_brief(Path(args.build_trend_canva_brief))
        except TrendVideoError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error
        print(f"Built Canva brief: {brief_path}")
        return

    if args.build_trend_video:
        try:
            trend_video_path = build_trend_video(Path(args.build_trend_video))
        except (ValueError, TrendVideoError) as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error
        print(f"Built trend video: {trend_video_path}")
        return

    if args.ship_sheet:
        try:
            row = find_row_for_slug(args.ship_sheet)
            ship_sheet_path = build_ship_sheet(Path(row.get("output_dir", "")), row)
        except ValueError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error

        print(f"Created ship sheet: {ship_sheet_path}")
        return

    if args.approve:
        try:
            row = update_status_by_slug(args.approve, "approved")
        except ValueError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error

        print(f"Approved: {row['product']}")
        print(f"Output folder: {row.get('output_dir', '')}")
        if args.auto_post:
            try_auto_post_row(args.approve, row, mode=args.post_mode)
        return

    if args.auto_post_approved:
        rows = [row for row in read_tracker_rows() if row.get("status") == "approved"]
        if not rows:
            print("No approved drafts found.")
            return
        for row in rows:
            product_slug = Path(row.get("output_dir", "")).name
            if product_slug:
                try_auto_post_row(product_slug, row, mode=args.post_mode)
        return

    if args.ready:
        try:
            row = update_status_by_slug(args.ready, "ready_to_post")
        except ValueError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error

        print(f"Ready to post: {row['product']}")
        print(f"Output folder: {row.get('output_dir', '')}")
        return

    if args.build_video:
        try:
            row = find_row_for_slug(args.build_video)
            video_path = build_final_video(Path(row.get("output_dir", "")))
            update_status_by_slug(args.build_video, "video_built")
        except (ValueError, VideoBuildError) as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error

        print(f"Built video: {video_path}")
        return

    if args.build_voiceover:
        try:
            row = find_row_for_slug(args.build_voiceover)
            voiceover_path = build_voiceover(
                Path(row.get("output_dir", "")),
                provider=args.voice_provider,
                voice_name=args.voice_name,
            )
            update_status_by_slug(args.build_voiceover, "voiceover_built")
        except (ValueError, VoiceoverError) as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error

        print(f"Built voiceover: {voiceover_path}")
        return

    if args.attach_image:
        if not args.image:
            print("Error: --image is required with --attach-image")
            raise SystemExit(1)
        try:
            row = find_row_for_slug(args.attach_image)
            image_path = persist_product_image(args.image, Path(row.get("output_dir", "")))
        except (ValueError, OSError) as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error

        print(f"Attached product image: {image_path}")
        return

    if args.set_canva:
        if not args.canva_edit_url and not args.canva_view_url:
            print("Error: provide --canva-edit-url or --canva-view-url with --set-canva")
            raise SystemExit(1)
        try:
            row = update_canva_links_by_slug(
                args.set_canva,
                edit_url=args.canva_edit_url,
                view_url=args.canva_view_url,
            )
        except ValueError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error

        print(f"Stored Canva links: {row['product']}")
        print(f"Edit URL: {row.get('canva_edit_url', '')}")
        print(f"View URL: {row.get('canva_view_url', '')}")
        return

    if args.mark_posted:
        if not args.posted_url:
            print("Error: --posted-url is required with --mark-posted")
            raise SystemExit(1)
        try:
            row = mark_posted_by_slug(args.mark_posted, args.posted_url)
        except ValueError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error

        print(f"Posted: {row['product']}")
        print(f"TikTok URL: {row.get('posted_url', '')}")
        return

    if args.update_metrics:
        try:
            row = update_metrics_by_slug(
                args.update_metrics,
                views=args.views,
                clicks=args.clicks,
                sales=args.sales,
                commission_earned=args.commission_earned,
            )
        except ValueError as error:
            print(f"Error: {error}")
            raise SystemExit(1) from error

        print(f"Updated metrics: {row['product']}")
        print(f"Views: {row.get('views', '')}")
        print(f"Sales: {row.get('sales', '')}")
        print(f"Commission earned: {row.get('commission_earned', '')}")
        return

    try:
        if args.csv:
            products = load_products_from_csv(Path(args.csv))
        else:
            products = [product_from_args(args) or collect_product_input()]
    except ValueError as error:
        print(f"Error: {error}")
        raise SystemExit(1) from error

    output_dirs = [build_draft_with_mode(product, use_ai=args.ai) for product in products]

    print(f"\nShopForge created {len(output_dirs)} draft package(s).")
    for output_dir in output_dirs:
        print(f"Output folder: {output_dir}")
    print(f"Generator: {'OpenAI API' if args.ai else 'template'}")
    print("No content was posted. These are draft files only.")


def try_auto_post_row(product_slug: str, row: dict[str, str], mode: str = TIKTOK_POST_MODE) -> None:
    """Try to upload one row through TikTok and update tracker status."""
    output_dir = Path(row.get("output_dir", ""))
    try:
        result = auto_post_output_folder(output_dir, mode=mode)
        posted_row = mark_auto_posted_by_slug(product_slug, posted_url=result["posted_url"], publish_id=result["publish_id"])
        if result.get("status") == "draft_uploaded":
            posted_row = update_status_by_slug(product_slug, "draft_uploaded")
    except TikTokPostError as error:
        update_status_by_slug(product_slug, "auto_post_blocked")
        print(f"Auto-post blocked for {row.get('product', product_slug)}: {error}")
        return

    if result.get("status") == "draft_uploaded":
        print(f"Draft upload submitted: {posted_row['product']}")
    else:
        print(f"Auto-post submitted: {posted_row['product']}")
    print(f"TikTok publish ID: {posted_row.get('tiktok_publish_id', '')}")


def find_row_for_slug(product_slug: str) -> dict[str, str]:
    """Find the newest tracker row for a product slug."""
    rows = read_tracker_rows()
    matching_rows = [
        row for row in rows if Path(row.get("output_dir", "")).name == product_slug
    ]
    if not matching_rows:
        raise ValueError(f"No tracker row found for slug: {product_slug}")
    return matching_rows[-1]


def persist_product_image(image_source: str, output_dir: Path) -> Path | None:
    """Copy or download a product image into the output folder."""
    if not image_source:
        return None

    parsed = urlparse(image_source)
    if parsed.scheme in {"http", "https"}:
        extension = Path(parsed.path).suffix or ".jpg"
        target = output_dir / f"product_image{extension}"
        with urlopen(image_source, timeout=30) as response:
            target.write_bytes(response.read())
    else:
        source = Path(image_source).expanduser()
        if not source.exists():
            raise OSError(f"Product image not found: {image_source}")
        target = output_dir / f"product_image{source.suffix or '.jpg'}"
        shutil.copy2(source, target)

    (output_dir / "product_image.txt").write_text(str(target), encoding="utf-8")
    return target


def build_ship_sheet(output_dir: Path, row: dict[str, str]) -> Path:
    """Create one simple posting sheet for manual upload or API posting."""
    caption_path = output_dir / "caption.txt"
    hashtags_path = output_dir / "hashtags.txt"
    video_path = first_existing_file(output_dir, POSTING_VIDEO_NAMES)
    voiceover_path = first_existing_file(output_dir, ["voiceover.mp3", "voiceover.wav"])
    product_image_path = first_existing_file(output_dir, ["product_image.jpg", "product_image.jpeg", "product_image.png", "product_image.webp"])
    ship_sheet_path = output_dir / "ship_sheet.txt"

    caption = caption_path.read_text(encoding="utf-8").strip() if caption_path.exists() else "-"
    hashtags = hashtags_path.read_text(encoding="utf-8").strip() if hashtags_path.exists() else "-"
    auto_post_ready = "yes" if TIKTOK_ACCESS_TOKEN and video_path else "no"

    lines = [
        f"Product: {row.get('product', output_dir.name)}",
        f"Slug: {output_dir.name}",
        f"Status: {row.get('status', '-')}",
        f"TikTok handle: {row.get('tiktok_handle', '') or '@shopforgefinds'}",
        f"Canva edit: {row.get('canva_edit_url', '') or '-'}",
        f"Canva view: {row.get('canva_view_url', '') or '-'}",
        f"Auto-post ready: {auto_post_ready}",
        "",
        "Assets:",
        f"Video: {video_path if video_path else '-'}",
        f"Voiceover: {voiceover_path if voiceover_path else '-'}",
        f"Product image: {product_image_path if product_image_path else '-'}",
        "",
        "Caption:",
        caption,
        "",
        "Hashtags:",
        hashtags,
        "",
        "Manual upload:",
        f"1. Upload {video_path.name if video_path else 'posting_video.mp4'} to TikTok.",
        "2. Paste the caption and hashtags.",
        "3. Publish from @shopforgefinds.",
        "4. Run --mark-posted with the live TikTok URL.",
    ]
    ship_sheet_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return ship_sheet_path


def first_existing_file(output_dir: Path, names: list[str]) -> Path | None:
    """Return the first existing file from a short list of names."""
    for name in names:
        path = output_dir / name
        if path.exists():
            return path
    return None


if __name__ == "__main__":
    main()
