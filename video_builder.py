"""Simple vertical video builder for ShopForge.

This creates a first-pass TikTok-ready MP4 from the generated script text.
It uses FFmpeg now, and can later be upgraded to use product clips, voiceover,
captions, and branded motion templates.
"""

from pathlib import Path
import re
import shutil
import subprocess
import textwrap


FINAL_VIDEO_NAME = "final_video.mp4"
VOICEOVER_NAMES = ["voiceover.mp3", "voiceover.wav"]
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
DEFAULT_CARD_SECONDS = 4


class VideoBuildError(RuntimeError):
    """Raised when ShopForge cannot build a video."""


def build_video_stub(output_dir: Path) -> Path:
    """Write a note explaining how to create the real video."""
    video_path = output_dir / "video_stub.txt"
    video_path.write_text(
        "Run this when the draft is approved:\n"
        f"python main.py --build-video {output_dir.name}\n\n"
        f"This creates {FINAL_VIDEO_NAME} with branded text cards.\n",
        encoding="utf-8",
    )
    return video_path


def build_final_video(output_dir: Path) -> Path:
    """Create a vertical MP4 from script.txt using FFmpeg ad cards."""
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise VideoBuildError("FFmpeg is not installed or not on PATH.")

    script_path = output_dir / "script.txt"
    if not script_path.exists():
        raise VideoBuildError(f"Missing script.txt in {output_dir}.")

    script_text = script_path.read_text(encoding="utf-8")
    cards = build_cards(script_text)
    if not cards:
        raise VideoBuildError("No script text found to render.")

    assets_dir = output_dir / "video_assets"
    assets_dir.mkdir(exist_ok=True)
    text_files = write_card_text_files(assets_dir, cards)
    product_name = infer_product_name(output_dir)
    ticker_text = build_ticker_text(product_name)
    price_badge = extract_price_badge(script_text)
    product_text_path = assets_dir / "product_name.txt"
    product_text_path.write_text(product_name, encoding="utf-8")
    output_path = output_dir / FINAL_VIDEO_NAME
    audio_path = find_voiceover(output_dir)
    product_image_path = find_product_image(output_dir)
    card_seconds = calculate_card_seconds(audio_path, len(text_files))

    command = build_ffmpeg_command(
        ffmpeg_path,
        text_files,
        product_text_path,
        output_path,
        card_seconds,
        audio_path,
        product_image_path,
        ticker_text,
        price_badge,
    )
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise VideoBuildError(result.stderr.strip() or "FFmpeg failed to build the video.")

    (output_dir / "video_build.txt").write_text(
        f"Built {FINAL_VIDEO_NAME}\n"
        "Format: vertical 1080x1920 MP4\n"
        "Source: script.txt ad cards\n"
        f"Voiceover: {audio_path.name if audio_path else 'none'}\n"
        f"Product image: {product_image_path.name if product_image_path else 'generated placeholder'}\n"
        "Next step: review the MP4, then use TikTok manual upload or official API posting.\n",
        encoding="utf-8",
    )

    return output_path


def build_cards(script: str) -> list[str]:
    """Turn the script into short on-screen text cards."""
    cards = []
    current_heading = ""
    current_lines = []

    for raw_line in script.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.endswith(":"):
            if current_heading or current_lines:
                cards.append(format_card(current_heading, current_lines))
            current_heading = line.rstrip(":")
            current_lines = []
        else:
            current_lines.append(line)

    if current_heading or current_lines:
        cards.append(format_card(current_heading, current_lines))

    return [card for card in cards if card.strip()]


def format_card(heading: str, lines: list[str]) -> str:
    """Format one card with a bold heading and wrapped body copy."""
    body = " ".join(lines).strip()
    wrapped_body = "\n".join(textwrap.wrap(body, width=26))
    if heading:
        return f"{heading.upper()}\n\n{wrapped_body}"
    return wrapped_body


def write_card_text_files(assets_dir: Path, cards: list[str]) -> list[Path]:
    """Save text cards so FFmpeg can read them without shell escaping issues."""
    paths = []
    for index, card in enumerate(cards):
        path = assets_dir / f"card_{index + 1}.txt"
        path.write_text(card, encoding="utf-8")
        paths.append(path)
    return paths


def build_ffmpeg_command(
    ffmpeg_path: str,
    text_files: list[Path],
    product_text_path: Path,
    output_path: Path,
    card_seconds: float,
    audio_path: Path | None,
    product_image_path: Path | None,
    ticker_text: str,
    price_badge: str,
) -> list[str]:
    """Build the FFmpeg command for a sequence of branded ad cards."""
    inputs = []
    filters = []
    concat_inputs = []
    font_path = Path("C:/Windows/Fonts/arialbd.ttf")
    font_arg = f"fontfile='{path_for_ffmpeg_filter(font_path)}':" if font_path.exists() else ""

    palette = [
        ("0x101820", "0x0C6F7A"),
        ("0x16251F", "0xC8942E"),
        ("0x0C2630", "0x1E6B4B"),
        ("0x221B2F", "0x0C6F7A"),
    ]
    total_duration = round(card_seconds * len(text_files), 2)

    for index, text_file in enumerate(text_files):
        bg_color, accent_color = palette[index % len(palette)]
        inputs.extend(
            [
                "-f",
                "lavfi",
                "-i",
                f"color=c={bg_color}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:d={card_seconds}:r=30",
            ]
        )
        label = f"v{index}"
        phase = index + 1
        phase_label = f"PHASE {phase}"
        product_y = 300 + (index % 2) * 30
        product_w = 690
        product_h = 560
        product_x = 195
        base_label = f"base{index}"
        card_entry_y = "1110+110*(1-min(max(t-0.12,0)/0.4,1))"
        card_entry_alpha = "min(max((t-0.08)/0.42,0),1)"
        ticker_x = f"w-mod(max(t-0.35,0)*(w+text_w)/{max(card_seconds - 0.1, 1.0):.2f},(w+text_w))"
        product_visual = (
            f"[{index}:v]"
            "drawbox=x=0:y=0:w=iw:h=ih:color=white@0.03:t=fill,"
            "drawgrid=width=180:height=180:thickness=2:color=white@0.045,"
            f"drawbox=x=54:y=54:w=972:h=170:color=black@0.20:t=fill,"
            f"drawbox=x=70:y=72:w=370:h=12:color={accent_color}@0.95:t=fill,"
            f"drawbox=x={product_x - 40}:y={product_y - 40}:w={product_w + 80}:h={product_h + 80}:color=black@0.30:t=fill,"
            f"drawbox=x={product_x}:y={product_y}:w={product_w}:h={product_h}:color=white@0.95:t=fill,"
            f"drawbox=x={product_x}:y={product_y}:w={product_w}:h=20:color={accent_color}@0.95:t=fill,"
            f"drawtext={font_arg}text='PRODUCT FIND':fontcolor={accent_color}:fontsize=42:"
            f"x={product_x + 54}:y={product_y + 52}"
        )
        if product_image_path:
            product_visual += f"[{base_label}];[{base_label}][img{index}]overlay=x=(W-w)/2:y={product_y + 108},"
        else:
            product_visual += (
                ","
                f"drawbox=x={product_x + 70}:y={product_y + 110}:w={product_w - 140}:h={product_h - 230}:color={accent_color}@0.12:t=fill,"
                f"drawbox=x={product_x + 120}:y={product_y + 170}:w={product_w - 240}:h={product_h - 340}:color={accent_color}@0.32:t=fill,"
            )

        scene_filter = (
            product_visual
            + f"drawbox=x={product_x + 36}:y={product_y + 410}:w={product_w - 72}:h=118:color=white@0.74:t=fill,"
            + f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(product_text_path)}':"
            + f"fontcolor=0x101820:fontsize=54:line_spacing=10:x={product_x + 54}:y={product_y + 436}:"
            + "fix_bounds=1,"
            + f"drawtext={font_arg}text='SHOPFORGE FINDS':fontcolor=white@0.95:fontsize=52:"
            + "x=70:y=96,"
            + f"drawtext={font_arg}text='Scroll-stopping product angle':fontcolor=white@0.78:fontsize=34:"
            + "x=70:y=154,"
            + f"drawtext={font_arg}text='#{phase} PICK':fontcolor=0x101820:fontsize=40:"
            + f"x=w-text_w-92:y=82:box=1:boxcolor={accent_color}@0.95:boxborderw=24,"
            + f"drawtext={font_arg}text='{price_badge}':fontcolor=0x101820:fontsize=36:"
            + "x=w-text_w-92:y=164:box=1:boxcolor=white@0.95:boxborderw=18,"
            + "drawbox=x=70:y=1030:w=940:h=520:color=black@0.52:t=fill,"
            + f"drawbox=x=70:y=1030:w=12:h=520:color={accent_color}@0.95:t=fill,"
            + f"drawbox=x=70:y=1004:w=940:h=10:color=white@0.15:t=fill,"
            + f"drawbox=x=70:y=1004:w=940*(t/{card_seconds:.2f}):h=10:color={accent_color}@0.95:t=fill,"
            + f"drawtext={font_arg}text='{phase_label}':fontcolor=white@0.74:fontsize=30:"
            + "x=120:y=1060,"
            + f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(text_file)}':"
            + f"fontcolor=white:fontsize=58:line_spacing=18:x=120:y={card_entry_y}:"
            + f"alpha={card_entry_alpha}:fix_bounds=1,"
            + "drawbox=x=0:y=1660:w=1080:h=130:color=white@0.08:t=fill,"
            + "drawtext="
            + f"{font_arg}text='@shopforgefinds':fontcolor=white@0.82:fontsize=42:"
            + "x=70:y=h-160,"
            + "drawtext="
            + f"{font_arg}text='Tap to compare before you buy':fontcolor=white@0.82:fontsize=42:"
            + "x=w-text_w-70:y=h-160,"
            + f"drawtext={font_arg}text='{ticker_text}':fontcolor=white@0.95:fontsize=38:"
            + f"x={ticker_x}:y=1706"
            + f"[{label}]"
        )
        filters.append(scene_filter)
        concat_inputs.append(f"[{label}]")

    if product_image_path:
        image_input_index = len(text_files)
        inputs.extend(["-loop", "1", "-t", str(total_duration), "-i", str(product_image_path)])
        split_outputs = "".join(f"[img{index}]" for index in range(len(text_files)))
        filters.insert(
            0,
            f"[{image_input_index}:v]"
            "scale=760:580:force_original_aspect_ratio=decrease,"
            "pad=760:580:(ow-iw)/2:(oh-ih)/2:color=white,"
            "setsar=1,"
            f"split={len(text_files)}{split_outputs}",
        )

    filters.append(f"{''.join(concat_inputs)}concat=n={len(text_files)}:v=1:a=0,format=yuv420p[v]")

    command = [
        ffmpeg_path,
        "-y",
        *inputs,
    ]

    if audio_path:
        command.extend(["-i", str(audio_path)])

    command.extend(["-filter_complex", ";".join(filters), "-map", "[v]"])
    if audio_path:
        audio_index = len(text_files) + (1 if product_image_path else 0)
        command.extend(["-map", f"{audio_index}:a", "-shortest"])
    command.extend(["-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", "-movflags", "+faststart", str(output_path)])
    return command


def path_for_ffmpeg_filter(path: Path) -> str:
    """Convert a Windows path into a form FFmpeg filters accept."""
    return str(path.resolve()).replace("\\", "/").replace(":", "\\:")


def calculate_card_seconds(audio_path: Path | None, card_count: int) -> float:
    """Use voiceover duration when possible so captions pace with the narration."""
    if not audio_path:
        return DEFAULT_CARD_SECONDS

    ffprobe_path = shutil.which("ffprobe")
    if not ffprobe_path:
        return DEFAULT_CARD_SECONDS

    result = subprocess.run(
        [
            ffprobe_path,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return DEFAULT_CARD_SECONDS

    try:
        duration = float(result.stdout.strip())
    except ValueError:
        return DEFAULT_CARD_SECONDS

    return max(3.0, round((duration + 1.5) / max(card_count, 1), 2))


def find_voiceover(output_dir: Path) -> Path | None:
    """Return the preferred voiceover file when one exists."""
    for name in VOICEOVER_NAMES:
        path = output_dir / name
        if path.exists():
            return path
    return None


def find_product_image(output_dir: Path) -> Path | None:
    """Return an attached product image when one exists."""
    for pattern in ("product_image.png", "product_image.jpg", "product_image.jpeg", "product_image.webp"):
        path = output_dir / pattern
        if path.exists():
            return path
    return None


def infer_product_name(output_dir: Path) -> str:
    """Infer a readable product name from the output folder name."""
    return output_dir.name.replace("-", " ").title()


def build_ticker_text(product_name: str) -> str:
    """Create a reusable scrolling ticker line for the ad footer."""
    clean_name = product_name.upper()
    return f"SHOPFORGE FINDS   {clean_name}   REAL PRODUCT VISUALS   QUICK BREAKDOWN   WATCH BEFORE YOU BUY   "


def extract_price_badge(script: str) -> str:
    """Pull a simple price badge from the script when possible."""
    match = re.search(r"(\$\d[\d,]*(?:\.\d{2})?)", script)
    if match:
        return match.group(1)
    return "CHECK PRICE"
