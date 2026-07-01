"""Build a sharper vertical video for trend-based TikTok posts."""

from __future__ import annotations

from pathlib import Path
import re
import shutil
import subprocess
import textwrap


VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
TREND_VIDEO_NAME = "posting_video.mp4"
CARD_SECONDS = 3.6
VOICEOVER_NAMES = ["voiceover.mp3", "voiceover.wav"]
CANVA_FRAME_DIR_NAMES = ["canva_frames", "canva_exports"]
CANVA_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
CARD_TRANSITION_SECONDS = 0.32
AUDIO_SAMPLE_RATE = 24000


class TrendVideoError(RuntimeError):
    """Raised when a trend video cannot be built."""


def build_trend_video(output_dir: Path, episode_label: str = "EP 1") -> Path:
    """Create a mini-series trend video from a growth post folder."""
    ffmpeg_path = shutil.which("ffmpeg")
    if not ffmpeg_path:
        raise TrendVideoError("FFmpeg is not installed or not on PATH.")

    script_path = output_dir / "script.txt"
    if not script_path.exists():
        raise TrendVideoError(f"Missing script.txt in {output_dir}.")

    cards = build_cards(script_path.read_text(encoding="utf-8"))
    if not cards:
        raise TrendVideoError("No trend script text found to render.")

    assets_dir = output_dir / "video_assets"
    assets_dir.mkdir(exist_ok=True)
    card_layers = write_card_layer_files(assets_dir, cards)
    canva_frames = find_canva_frames(output_dir, len(card_layers))
    output_path = output_dir / TREND_VIDEO_NAME
    audio_path = find_voiceover(output_dir)
    card_durations = calculate_card_durations(audio_path, cards)

    resolved_episode_label = episode_label if episode_label != "EP 1" else infer_episode_label(output_dir)

    command = build_ffmpeg_command(
        ffmpeg_path,
        cards,
        card_layers,
        output_path,
        resolved_episode_label,
        card_durations,
        audio_path,
        canva_frames,
    )
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise TrendVideoError(result.stderr.strip() or "FFmpeg failed to build the trend video.")

    return output_path


def build_cards(script_text: str) -> list[dict[str, str]]:
    """Turn trend script sections into styled card data."""
    sections = parse_sections(script_text)
    cards: list[dict[str, str]] = []

    hook = sections.get("Hook", "").strip()
    if hook:
        cards.append(
            {
                "kind": "hook",
                "label": "TREND WATCH",
                "title": "3 BEAUTY TRENDS WORTH WATCHING",
                "subtitle": "",
                "detail": "",
                "text": hook,
            }
        )

    body = sections.get("Body", "").strip()
    if body:
        body_paragraphs = [paragraph.strip() for paragraph in body.split("\n\n") if paragraph.strip()]
        for index, paragraph in enumerate(body_paragraphs[:3], start=1):
            trend_title = extract_trend_title(paragraph) or f"TREND {index}"
            cards.append(
                {
                    "kind": "trend",
                    "label": f"TREND {index}",
                    "title": trend_title.upper(),
                    "subtitle": extract_support_line(paragraph),
                    "detail": extract_detail_line(paragraph),
                    "text": paragraph,
                }
            )

    close = sections.get("Close", "").strip()
    if close:
        cards.append(
                {
                    "kind": "close",
                    "label": "FOLLOW FOR MORE",
                    "title": "FOLLOW FOR MORE BEAUTY TRENDS",
                    "subtitle": "@SHOPFORGEFINDS",
                    "detail": "",
                    "text": close,
                }
            )

    return cards


def parse_sections(script_text: str) -> dict[str, str]:
    """Parse a simple Hook/Body/Close script file."""
    sections: dict[str, str] = {}
    current_heading = ""
    current_lines: list[str] = []

    for raw_line in script_text.splitlines():
        line = raw_line.strip()
        if not line:
            current_lines.append("")
            continue
        if line.endswith(":"):
            if current_heading:
                sections[current_heading] = "\n".join(current_lines).strip()
            current_heading = line.rstrip(":")
            current_lines = []
        else:
            current_lines.append(line)

    if current_heading:
        sections[current_heading] = "\n".join(current_lines).strip()

    return sections


def extract_trend_title(paragraph: str) -> str:
    """Extract the short trend title from the paragraph opening."""
    match = re.search(r"Trend\s+\w+\s+is\s+(.+?)\.", paragraph, flags=re.IGNORECASE)
    if not match:
        return ""
    return clean_phrase(match.group(1))


def extract_support_line(paragraph: str) -> str:
    """Create a short slash-separated support line."""
    sentences = split_sentences(paragraph)
    if len(sentences) < 2:
        return "SAVE THIS / FOLLOW FOR MORE"

    working = sentences[1]
    cleanup_prefixes = [
        "People are paying way more attention to ",
        "Think ",
    ]
    for prefix in cleanup_prefixes:
        if working.startswith(prefix):
            working = working[len(prefix):]

    for marker in [
        " are getting ",
        " are winning ",
        " are beating ",
        " is getting ",
        " is winning ",
        " is beating ",
        " instantly ",
        " instantly make ",
        " make a ",
        " make ",
        " makes a ",
        " makes ",
        " feel ",
        " feels ",
    ]:
        working = working.split(marker)[0]
    working = working.split(" because ")[0]
    working = working.split(" instead of ")[0]
    working = working.replace(" and ", ", ")
    parts = [clean_phrase(part).lower() for part in working.split(",") if clean_phrase(part)]
    if not parts:
        return "SAVE THIS / FOLLOW FOR MORE"
    short_parts = [shorten_phrase(part, max_words=3, max_chars=22) for part in parts[:3]]
    return " / ".join(short_parts).upper()


def extract_detail_line(paragraph: str) -> str:
    """Create one readable supporting sentence for the card body."""
    sentences = split_sentences(paragraph)
    if len(sentences) >= 2:
        return shorten_sentence(sentences[1], 110)
    return shorten_sentence(paragraph, 110)


def split_sentences(text: str) -> list[str]:
    """Split a short paragraph into sentence-like chunks."""
    return [chunk.strip() for chunk in re.split(r"(?<=[.!?])\s+", text.strip()) if chunk.strip()]


def clean_phrase(text: str) -> str:
    """Normalize a phrase for card display."""
    return text.strip().strip(" .,!?:;")


def shorten_sentence(text: str, max_length: int) -> str:
    """Trim long sentences for cleaner on-video text."""
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_length:
        return cleaned
    trimmed = cleaned[: max_length - 3].rsplit(" ", 1)[0]
    return f"{trimmed}..."


def shorten_phrase(text: str, max_words: int, max_chars: int) -> str:
    """Trim overlay phrases so subtitle stacks stay compact."""
    words = text.split()
    trimmed = " ".join(words[:max_words])
    if len(trimmed) <= max_chars:
        return trimmed
    return trimmed[:max_chars].rsplit(" ", 1)[0]


def wrap_text(text: str, width: int) -> str:
    """Wrap text into drawtext-friendly lines."""
    return "\n".join(textwrap.wrap(text, width=width))


def infer_episode_label(output_dir: Path) -> str:
    """Infer an episode label from the folder name when possible."""
    match = re.search(r"post[-_](\d+)", output_dir.name, flags=re.IGNORECASE)
    if not match:
        return "EP 1"
    return f"EP {match.group(1)}"


def write_card_layer_files(assets_dir: Path, cards: list[dict[str, str]]) -> list[dict[str, Path]]:
    """Write each card layer to files for FFmpeg drawtext."""
    layer_files: list[dict[str, Path]] = []
    for index, card in enumerate(cards, start=1):
        layer_paths = {
            "label": assets_dir / f"card_{index}_label.txt",
            "title": assets_dir / f"card_{index}_title.txt",
            "subtitle": assets_dir / f"card_{index}_subtitle.txt",
            "detail": assets_dir / f"card_{index}_detail.txt",
        }
        layer_paths["label"].write_text(wrap_text(card["label"], width=18), encoding="utf-8")
        layer_paths["title"].write_text(wrap_text(card["title"], width=13), encoding="utf-8")
        layer_paths["subtitle"].write_text(wrap_text(card["subtitle"], width=18), encoding="utf-8")
        layer_paths["detail"].write_text(wrap_text(card["detail"], width=26), encoding="utf-8")
        layer_files.append(layer_paths)
    return layer_files


def build_ffmpeg_command(
    ffmpeg_path: str,
    cards: list[dict[str, str]],
    card_layers: list[dict[str, Path]],
    output_path: Path,
    episode_label: str,
    card_durations: list[float],
    audio_path: Path | None,
    canva_frames: list[Path] | None,
) -> list[str]:
    """Build an FFmpeg command for a punchy text-led mini-series video."""
    command: list[str] = [ffmpeg_path, "-y"]
    filters: list[str] = []
    font_path = Path("C:/Windows/Fonts/arialbd.ttf")
    font_arg = f"fontfile='{path_for_ffmpeg_filter(font_path)}':" if font_path.exists() else ""

    palettes = [
        {"bg": "0x161217", "accent": "0xD4AF37", "text": "0xFFF8F0", "muted": "0xE7D7BC"},
        {"bg": "0x241A21", "accent": "0xE8C27A", "text": "0xFFF8F2", "muted": "0xEADCCB"},
        {"bg": "0x14181F", "accent": "0xC8A96B", "text": "0xF8F5F0", "muted": "0xD9CEC0"},
        {"bg": "0x22171B", "accent": "0xE3B86C", "text": "0xFFF9F1", "muted": "0xE6D6C4"},
        {"bg": "0x18161C", "accent": "0xD9B26F", "text": "0xFAF6F0", "muted": "0xDED2C5"},
    ]

    for index, card in enumerate(cards):
        card_seconds = card_durations[index]
        palette = palettes[index % len(palettes)]
        if canva_frames:
            command.extend(["-loop", "1", "-t", f"{card_seconds:.2f}", "-i", str(canva_frames[index])])
            filters.append(
                build_canva_card_filter(
                    index=index,
                    card=card,
                    layer_paths=card_layers[index],
                    episode_label=episode_label,
                    card_seconds=card_seconds,
                    palette=palette,
                    font_arg=font_arg,
                )
            )
        else:
            command.extend(
                [
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=c={palette['bg']}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:d={card_seconds}:r=30",
                ]
            )
            filters.append(
                build_generated_card_filter(
                    index=index,
                    card=card,
                    layer_paths=card_layers[index],
                    episode_label=episode_label,
                    card_seconds=card_seconds,
                    palette=palette,
                    font_arg=font_arg,
                )
            )
    filters.append(build_transition_chain(len(cards), card_durations))

    if audio_path:
        command.extend(["-i", str(audio_path)])
        filters.append(build_audio_mix_filter(card_durations, len(cards)))

    command.extend(["-filter_complex", ";".join(filters), "-map", "[v]"])

    if audio_path:
        command.extend(["-map", "[a]", "-shortest"])

    command.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-movflags",
            "+faststart",
        ]
    )
    if audio_path:
        command.extend(["-c:a", "aac", "-b:a", "160k"])
    command.append(str(output_path))
    return command


def build_transition_chain(card_count: int, card_durations: list[float]) -> str:
    """Crossfade video cards together so each new slide transitions in."""
    if card_count == 1:
        return "[v0]format=yuv420p[v]"

    filters: list[str] = []
    current_label = "[v0]"
    elapsed = card_durations[0]

    for index in range(1, card_count):
        transition = min(CARD_TRANSITION_SECONDS, max(card_durations[index - 1] - 0.35, 0.12), max(card_durations[index] - 0.35, 0.12))
        offset = max(elapsed - transition, 0)
        next_label = f"[vx{index}]"
        filters.append(
            f"{current_label}[v{index}]xfade=transition=fade:duration={transition:.2f}:offset={offset:.2f}{next_label}"
        )
        elapsed = elapsed + card_durations[index] - transition
        current_label = next_label

    filters.append(f"{current_label}format=yuv420p[v]")
    return ";".join(filters)


def build_audio_mix_filter(card_durations: list[float], audio_input_index: int) -> str:
    """Add a subtle music bed and soft transition hits under the voiceover."""
    total_duration = round(sum(card_durations), 2)
    sections = [
        f"sine=f=196:r={AUDIO_SAMPLE_RATE}:d={total_duration},volume=0.010[bed0]",
        f"sine=f=392:r={AUDIO_SAMPLE_RATE}:d={total_duration},volume=0.006[bed1]",
        f"[bed0][bed1]amix=inputs=2:normalize=0,lowpass=f=900,highpass=f=120,afade=t=in:st=0:d=0.5,afade=t=out:st={max(total_duration - 0.6, 0):.2f}:d=0.6[bed]",
    ]

    elapsed = 0.0
    hit_labels: list[str] = []
    for index in range(1, len(card_durations)):
        elapsed += card_durations[index - 1]
        hit_offset = max(elapsed - (CARD_TRANSITION_SECONDS / 2), 0)
        label = f"hit{index}"
        hit_labels.append(f"[{label}]")
        sections.append(
            f"sine=f={660 + (index * 40)}:r={AUDIO_SAMPLE_RATE}:d=0.10,volume=0.014,"
            f"afade=t=out:st=0:d=0.10,adelay={int(hit_offset * 1000)}|{int(hit_offset * 1000)}[{label}]"
        )

    mix_inputs = [f"[{audio_input_index}:a]", "[bed]", *hit_labels]
    sections.append(
        f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:normalize=0,"
        "volume=1.10,"
        "alimiter=limit=0.92,"
        "afade=t=in:st=0:d=0.15[a]"
    )
    return ";".join(sections)


def build_generated_card_filter(
    index: int,
    card: dict[str, str],
    layer_paths: dict[str, Path],
    episode_label: str,
    card_seconds: float,
    palette: dict[str, str],
    font_arg: str,
) -> str:
    """Build the FFmpeg filter for one auto-generated graphic card."""
    input_ref = f"[{index}:v]"
    fade_out_start = max(card_seconds - 0.22, 0)
    base = [
        f"{input_ref}fade=t=in:st=0:d=0.18,fade=t=out:st={fade_out_start:.2f}:d=0.18,drawbox=x=0:y=0:w=iw:h=ih:color=white@0.015:t=fill",
        "drawgrid=width=180:height=180:thickness=2:color=white@0.025",
        f"drawbox=x=52:y=52:w=976:h=1816:color=white@0.06:t=3",
        f"drawbox=x=76:y=84:w=286:h=86:color={palette['accent']}@0.94:t=fill",
        f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['label'])}':fontcolor=0x111827:fontsize=34:x=104:y=108",
        f"drawtext={font_arg}text='SHOPFORGE':fontcolor={palette['muted']}:fontsize=34:x=774:y=102",
        f"drawtext={font_arg}text='{episode_label}':fontcolor={palette['accent']}:fontsize=30:x=834:y=142",
        f"drawbox=x=76:y=234:w=928*(t/{card_seconds:.2f}):h=10:color={palette['accent']}@0.96:t=fill",
    ]

    if card["kind"] == "hook":
        base.extend(
            [
                f"drawbox=x=76:y=380:w=928:h=880:color=black@0.28:t=fill",
                "drawbox=x=106:y=420:w=18:h=800:color=white@0.16:t=fill",
                f"drawtext={font_arg}text='03':fontcolor={palette['accent']}@0.18:fontsize=360:x=654:y=340",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['title'])}':fontcolor={palette['text']}:fontsize=104:line_spacing=8:x=120:y=520",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['subtitle'])}':fontcolor={palette['accent']}:fontsize=48:line_spacing=10:x=124:y=792",
                f"drawbox=x=76:y=1328:w=928:h=214:color=black@0.34:t=fill",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['detail'])}':fontcolor={palette['muted']}:fontsize=40:line_spacing=14:x=120:y=1388",
            ]
        )
    elif card["kind"] == "close":
        base.extend(
            [
                f"drawbox=x=76:y=360:w=928:h=980:color=black@0.30:t=fill",
                f"drawbox=x=76:y=1498:w=928:h=146:color={palette['accent']}@0.92:t=fill",
                f"drawtext={font_arg}text='FOLLOW':fontcolor={palette['accent']}@0.18:fontsize=228:x=112:y=404",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['title'])}':fontcolor={palette['text']}:fontsize=84:line_spacing=8:x=(w-text_w)/2:y=742",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['subtitle'])}':fontcolor={palette['muted']}:fontsize=38:line_spacing=10:x=(w-text_w)/2:y=942",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['detail'])}':fontcolor=0x111827:fontsize=34:line_spacing=10:x=(w-text_w)/2:y=1550",
            ]
        )
    else:
        trend_number = str(index)
        base.extend(
            [
                f"drawbox=x=76:y=330:w=928:h=1010:color=black@0.24:t=fill",
                f"drawbox=x=76:y=330:w=22:h=1010:color={palette['accent']}@0.96:t=fill",
                f"drawbox=x=776:y=390:w=178:h=178:color={palette['accent']}@0.92:t=fill",
                f"drawtext={font_arg}text='{trend_number}':fontcolor=0x111827:fontsize=88:x=838:y=426",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['title'])}':fontcolor={palette['text']}:fontsize=78:line_spacing=8:x=128:y=456",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['subtitle'])}':fontcolor={palette['accent']}:fontsize=36:line_spacing=10:x=128:y=720",
                f"drawbox=x=128:y=834:w=772:h=250:color=white@0.06:t=fill",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['detail'])}':fontcolor={palette['muted']}:fontsize=42:line_spacing=16:x=160:y=900",
                f"drawtext={font_arg}text='SAVE THIS':fontcolor={palette['text']}:fontsize=34:x=128:y=1512",
                f"drawtext={font_arg}text='FOLLOW FOR PART {min(index + 1, 4)}':fontcolor={palette['accent']}:fontsize=34:x=694:y=1512",
            ]
        )

    base.append(f"[v{index}]")
    return ",".join(base)


def build_canva_card_filter(
    index: int,
    card: dict[str, str],
    layer_paths: dict[str, Path],
    episode_label: str,
    card_seconds: float,
    palette: dict[str, str],
    font_arg: str,
) -> str:
    """Build the FFmpeg filter for one Canva-based frame."""
    frame_count = max(int(card_seconds * 30), 1)
    intro_alpha = "if(lt(t,0.35),t/0.35,1)"
    title_alpha = "if(lt(t,0.6),t/0.6,1)"
    detail_alpha = "if(lt(t,0.95),t/0.95,1)"
    fade_out_start = max(card_seconds - 0.22, 0)

    chain_parts = [
        f"[{index}:v]scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}:force_original_aspect_ratio=increase",
        f"crop={VIDEO_WIDTH}:{VIDEO_HEIGHT}",
        (
            "zoompan="
            "z='min(zoom+0.0008,1.08)':"
            "x='iw/2-(iw/zoom/2)':"
            "y='ih/2-(ih/zoom/2)':"
            f"d={frame_count}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps=30"
        ),
        f"fade=t=in:st=0:d=0.18",
        f"fade=t=out:st={fade_out_start:.2f}:d=0.18",
        "drawbox=x=0:y=0:w=iw:h=156:color=black@0.18:t=fill",
        "drawbox=x=48:y=h-760:w=984:h=542:color=black@0.34:t=fill",
        "drawbox=x=48:y=h-194:w=984:h=146:color=black@0.32:t=fill",
        f"drawbox=x=64:y=52:w=324:h=58:color={palette['accent']}@0.88:t=fill:enable='gte(t,0)'",
        f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['label'])}':fontcolor=0x1A1714:fontsize=26:x=92:y=68:alpha='{intro_alpha}'",
        f"drawtext={font_arg}text='SHOPFORGE BEAUTY':fontcolor={palette['text']}:fontsize=36:x=64:y=120:alpha='{intro_alpha}'",
        f"drawtext={font_arg}text='{episode_label}':fontcolor={palette['accent']}:fontsize=26:x=w-text_w-82:y=64:alpha='{intro_alpha}'",
    ]

    if card["kind"] == "hook":
        chain_parts.extend(
            [
                "drawbox=x=72:y=h-846:w=284:h=82:color=black@0.28:t=fill",
                f"drawtext={font_arg}text='TREND':fontcolor={palette['accent']}:fontsize=62:borderw=3:bordercolor=0x000000@0.40:shadowcolor=0x000000@0.30:shadowx=0:shadowy=4:x=96:y=h-822:alpha='{intro_alpha}'",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['title'])}':fontcolor={palette['text']}:fontsize=82:line_spacing=10:borderw=3:bordercolor=0x000000@0.38:shadowcolor=0x000000@0.28:shadowx=0:shadowy=4:x=84:y=h-548:alpha='{title_alpha}'",
                "drawbox=x=78:y=h-350:w=924:h=110:color=black@0.32:t=fill",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['detail'])}':fontcolor={palette['muted']}:fontsize=32:line_spacing=10:borderw=1:bordercolor=0x000000@0.24:x=94:y=h-322:alpha='{detail_alpha}'",
            ]
        )
    elif card["kind"] == "close":
        chain_parts.extend(
            [
                "drawbox=x=74:y=h-844:w=312:h=82:color=black@0.28:t=fill",
                f"drawtext={font_arg}text='FOLLOW':fontcolor={palette['accent']}:fontsize=60:borderw=3:bordercolor=0x000000@0.40:shadowcolor=0x000000@0.30:shadowx=0:shadowy=4:x=96:y=h-820:alpha='{intro_alpha}'",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['title'])}':fontcolor={palette['text']}:fontsize=70:line_spacing=10:borderw=3:bordercolor=0x000000@0.38:shadowcolor=0x000000@0.28:shadowx=0:shadowy=4:x=86:y=h-546:alpha='{title_alpha}'",
                "drawbox=x=82:y=h-346:w=660:h=82:color=black@0.34:t=fill",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['subtitle'])}':fontcolor={palette['accent']}:fontsize=34:line_spacing=8:borderw=1:bordercolor=0x000000@0.24:x=106:y=h-324:alpha='{detail_alpha}'",
            ]
        )
    else:
        chain_parts.extend(
            [
                "drawbox=x=80:y=h-688:w=690:h=184:color=black@0.30:t=fill",
                f"drawbox=x=770:y=h-688:w=232:h=184:color={palette['accent']}@0.88:t=fill",
                f"drawtext={font_arg}text='{index}':fontcolor=0x1A1714:fontsize=92:borderw=1:bordercolor=white@0.16:x=852:y=h-634:alpha='{intro_alpha}'",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['title'])}':fontcolor={palette['text']}:fontsize=62:line_spacing=12:borderw=3:bordercolor=0x000000@0.38:shadowcolor=0x000000@0.28:shadowx=0:shadowy=4:x=98:y=h-652:alpha='{title_alpha}'",
                "drawbox=x=84:y=h-434:w=812:h=82:color=black@0.24:t=fill",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['subtitle'])}':fontcolor={palette['accent']}:fontsize=28:line_spacing=10:borderw=1:bordercolor=0x000000@0.20:x=108:y=h-408:alpha='{title_alpha}'",
                "drawbox=x=84:y=h-328:w=916:h=116:color=black@0.36:t=fill",
                f"drawtext={font_arg}textfile='{path_for_ffmpeg_filter(layer_paths['detail'])}':fontcolor={palette['muted']}:fontsize=31:line_spacing=12:borderw=1:bordercolor=0x000000@0.24:x=108:y=h-296:alpha='{detail_alpha}'",
            ]
        )

    chain_parts.extend(
        [
            f"drawbox=x=64:y=h-72:w=952*(t/{card_seconds:.2f}):h=10:color={palette['accent']}@0.96:t=fill",
        ]
    )

    chain = ",".join(chain_parts)
    return f"{chain}[v{index}]"


def find_voiceover(output_dir: Path) -> Path | None:
    """Return an existing trend voiceover file when one exists."""
    for name in VOICEOVER_NAMES:
        path = output_dir / name
        if path.exists():
            return path
    return None


def find_canva_frames(output_dir: Path, card_count: int) -> list[Path] | None:
    """Return Canva-exported frame images when enough are present."""
    for directory_name in CANVA_FRAME_DIR_NAMES:
        frames_dir = output_dir / directory_name
        if not frames_dir.exists():
            continue

        frame_paths = sorted(
            path for path in frames_dir.iterdir()
            if path.is_file() and path.suffix.lower() in CANVA_IMAGE_SUFFIXES
        )
        if len(frame_paths) >= card_count:
            return frame_paths[:card_count]

    return None


def calculate_card_seconds(audio_path: Path | None, card_count: int) -> float:
    """Use voiceover duration when available for better pacing."""
    if not audio_path:
        return CARD_SECONDS

    ffprobe_path = shutil.which("ffprobe")
    if not ffprobe_path:
        return CARD_SECONDS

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
        return CARD_SECONDS

    try:
        duration = float(result.stdout.strip())
    except ValueError:
        return CARD_SECONDS

    return max(2.8, round((duration + 0.8) / max(card_count, 1), 2))


def calculate_card_durations(audio_path: Path | None, cards: list[dict[str, str]]) -> list[float]:
    """Allocate per-card timing based on spoken density and card role."""
    if not cards:
        return []

    if not audio_path:
        return [CARD_SECONDS] * len(cards)

    ffprobe_path = shutil.which("ffprobe")
    if not ffprobe_path:
        return [CARD_SECONDS] * len(cards)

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
        return [CARD_SECONDS] * len(cards)

    try:
        duration = float(result.stdout.strip())
    except ValueError:
        return [CARD_SECONDS] * len(cards)

    total_target = duration + 0.9
    minimums: list[float] = []
    weights: list[float] = []

    for card in cards:
        word_count = len(card.get("text", "").split())
        if card["kind"] == "hook":
            minimums.append(3.2)
            weights.append(word_count + 2)
        elif card["kind"] == "close":
            minimums.append(2.7)
            weights.append(word_count + 1)
        else:
            minimums.append(4.8)
            weights.append(word_count + 3)

    base_total = sum(minimums)
    if total_target <= base_total:
        scaled = [round(total_target / len(cards), 2)] * len(cards)
        return scaled

    extra = total_target - base_total
    weight_total = sum(weights) or len(cards)
    durations = [
        round(minimums[index] + extra * (weights[index] / weight_total), 2)
        for index in range(len(cards))
    ]

    drift = round(total_target - sum(durations), 2)
    durations[-1] = round(durations[-1] + drift, 2)
    return durations


def build_canva_brief(output_dir: Path, episode_label: str = "EP 1") -> Path:
    """Create a Canva design brief and export checklist for one trend post folder."""
    script_path = output_dir / "script.txt"
    if not script_path.exists():
        raise TrendVideoError(f"Missing script.txt in {output_dir}.")

    cards = build_cards(script_path.read_text(encoding="utf-8"))
    if not cards:
        raise TrendVideoError("No trend script text found to build a Canva brief.")

    canva_dir = output_dir / "canva_frames"
    canva_dir.mkdir(exist_ok=True)
    brief_path = output_dir / "canva_graphics_brief.txt"

    lines = [
        "ShopForge Canva Graphics Brief",
        "",
        "Goal:",
        "Create richer 9:16 vertical graphics for a short TikTok trend video.",
        "",
        "Design direction:",
        "- premium beauty editorial",
        "- bold headline hierarchy",
        "- high contrast text",
        "- luxe product and texture imagery",
        "- modern magazine feel",
        "- no childish stickers",
        "- no weak pastel wash",
        "- no clutter",
        "",
        f"Episode label: {episode_label}",
        "Brand handle: @shopforgefinds",
        "",
        "Pages to create in Canva:",
    ]

    for index, card in enumerate(cards, start=1):
        lines.extend(
            [
                "",
                f"Page {index}",
                f"Label: {card['label']}",
                f"Main copy: {card['text']}",
            ]
        )

    lines.extend(
        [
            "",
            "Export steps:",
            f"1. Export one PNG per page into {canva_dir}",
            "2. Name them in order like 01.png, 02.png, 03.png",
            f"3. Run: python main.py --build-trend-video \"{output_dir}\"",
            "",
            "Renderer behavior:",
            "- If canva_frames has enough exported images, ShopForge will use them instead of plain text cards.",
            "- ShopForge still adds subtle pacing polish and keeps the voiceover synced.",
        ]
    )

    brief_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return brief_path


def path_for_ffmpeg_filter(path: Path) -> str:
    """Convert a Windows path into FFmpeg filter-safe text."""
    return str(path.resolve()).replace("\\", "/").replace(":", "\\:")
