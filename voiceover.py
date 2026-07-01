"""Voiceover generation for ShopForge.

OpenAI TTS is the primary voice path. The local Windows speech engine remains
as a fallback so ShopForge can still make drafts without an API key.
"""

from pathlib import Path
import re
import subprocess

from config import OPENAI_API_KEY, OPENAI_TTS_INSTRUCTIONS, OPENAI_TTS_MODEL, OPENAI_TTS_VOICE

OPENAI_VOICEOVER_NAME = "voiceover.mp3"
WINDOWS_VOICEOVER_NAME = "voiceover.wav"


class VoiceoverError(RuntimeError):
    """Raised when voiceover generation fails."""


def create_voiceover_stub(output_dir: Path, script: str) -> Path:
    """Write a note explaining the real voiceover command."""
    voiceover_path = output_dir / "voiceover_stub.txt"
    voiceover_path.write_text(
        "Run this when the draft is approved:\n"
        f"python main.py --build-voiceover {output_dir.name}\n\n"
        f"This creates {OPENAI_VOICEOVER_NAME} with OpenAI TTS when OPENAI_API_KEY is set.\n"
        f"Fallback: {WINDOWS_VOICEOVER_NAME} using local Windows text-to-speech.\n",
        encoding="utf-8",
    )
    return voiceover_path


def build_voiceover(output_dir: Path, provider: str = "auto", voice_name: str = "") -> Path:
    """Create a voiceover from script.txt."""
    script_path = output_dir / "script.txt"
    if not script_path.exists():
        raise VoiceoverError(f"Missing script.txt in {output_dir}.")

    narration = script_to_narration(script_path.read_text(encoding="utf-8"))
    if not narration:
        raise VoiceoverError("No narration text found in script.txt.")

    if provider not in {"auto", "openai", "windows"}:
        raise VoiceoverError("Voice provider must be auto, openai, or windows.")

    if provider in {"auto", "openai"} and OPENAI_API_KEY:
        return build_openai_voiceover(output_dir, narration, voice_name=voice_name)

    if provider == "openai":
        raise VoiceoverError("OPENAI_API_KEY is not set.")

    return build_windows_voiceover(output_dir, narration, voice_name=voice_name)


def build_openai_voiceover(output_dir: Path, narration: str, voice_name: str = "") -> Path:
    """Create voiceover.mp3 with OpenAI text-to-speech."""
    try:
        from openai import OpenAI
    except ImportError as error:
        raise VoiceoverError("The openai package is not installed. Run: pip install -r requirements.txt") from error

    output_path = output_dir / OPENAI_VOICEOVER_NAME
    client = OpenAI(api_key=OPENAI_API_KEY)
    selected_voice = voice_name or OPENAI_TTS_VOICE

    try:
        with client.audio.speech.with_streaming_response.create(
            model=OPENAI_TTS_MODEL,
            voice=selected_voice,
            input=narration,
            instructions=OPENAI_TTS_INSTRUCTIONS,
            response_format="mp3",
        ) as response:
            response.stream_to_file(output_path)
    except Exception as error:
        raise VoiceoverError(f"OpenAI TTS failed: {error}") from error

    (output_dir / "voiceover_build.txt").write_text(
        f"Built {OPENAI_VOICEOVER_NAME}\n"
        f"Provider: OpenAI TTS\n"
        f"Model: {OPENAI_TTS_MODEL}\n"
        f"Voice: {selected_voice}\n"
        "Next step: run python main.py --build-video "
        f"{output_dir.name}\n",
        encoding="utf-8",
    )
    return output_path


def build_windows_voiceover(output_dir: Path, narration: str, voice_name: str = "") -> Path:
    """Create voiceover.wav using Windows text-to-speech."""
    output_path = output_dir / WINDOWS_VOICEOVER_NAME
    ps1_path = output_dir / "video_assets" / "build_voiceover.ps1"
    ps1_path.parent.mkdir(exist_ok=True)
    ps1_path.write_text(build_powershell_script(narration, output_path, voice_name=voice_name), encoding="utf-8")

    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ps1_path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise VoiceoverError(result.stderr.strip() or "Windows text-to-speech failed.")

    if not output_path.exists():
        raise VoiceoverError("Windows text-to-speech did not create voiceover.wav.")

    (output_dir / "voiceover_build.txt").write_text(
        f"Built {WINDOWS_VOICEOVER_NAME}\n"
        "Provider: local Windows text-to-speech\n"
        f"Voice hint: {voice_name or 'default female-first selection'}\n"
        "Next step: run python main.py --build-video "
        f"{output_dir.name}\n",
        encoding="utf-8",
    )
    return output_path


def script_to_narration(script: str) -> str:
    """Remove section labels and prepare script text for spoken narration."""
    lines = []
    for raw_line in script.splitlines():
        line = raw_line.strip()
        if not line or line.endswith(":"):
            continue
        lines.append(line)
    narration = " ".join(lines)
    narration = re.sub(r"\s+", " ", narration).strip()
    return narration


def build_powershell_script(narration: str, output_path: Path, voice_name: str = "") -> str:
    """Create a PowerShell script that writes a WAV file through System.Speech."""
    safe_text = narration.replace("'", "''")
    safe_output = str(output_path.resolve()).replace("'", "''")
    safe_voice = voice_name.replace("'", "''")
    return f"""
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$speaker.Rate = 1
$speaker.Volume = 100
$voices = $speaker.GetInstalledVoices() | ForEach-Object {{ $_.VoiceInfo.Name }}
if ('{safe_voice}') {{
    foreach ($name in $voices) {{
        if ($name -match '{safe_voice}') {{
            $speaker.SelectVoice($name)
            break
        }}
    }}
}} else {{
    foreach ($name in $voices) {{
        if ($name -match 'Zira|Hazel|Aria|Jenny|Sonia|Susan|Female') {{
            $speaker.SelectVoice($name)
            break
        }}
    }}
}}
$speaker.SetOutputToWaveFile('{safe_output}')
$speaker.Speak('{safe_text}')
$speaker.Dispose()
""".strip()
