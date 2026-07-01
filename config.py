"""Configuration for ShopForge.

Environment variables live here so API keys and provider settings are not
hard-coded into the app. The MVP does not require an API key yet.
"""

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
TRACKER_PATH = PROJECT_ROOT / "tracker.csv"
DEFAULT_TIKTOK_HANDLE = os.getenv("TIKTOK_HANDLE", "@shopforgefinds")
TIKTOK_ACCESS_TOKEN = os.getenv("TIKTOK_ACCESS_TOKEN")
TIKTOK_PRIVACY_LEVEL = os.getenv("TIKTOK_PRIVACY_LEVEL", "SELF_ONLY")
TIKTOK_AUTO_POST = os.getenv("TIKTOK_AUTO_POST", "false").lower() == "true"
TIKTOK_POST_MODE = os.getenv("TIKTOK_POST_MODE", "draft").strip().lower() or "draft"
TIKTOK_DIRECT_INIT_URL = os.getenv(
    "TIKTOK_DIRECT_INIT_URL",
    "https://open.tiktokapis.com/v2/post/publish/video/init/",
)
TIKTOK_DRAFT_INIT_URL = os.getenv(
    "TIKTOK_DRAFT_INIT_URL",
    "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/",
)
SHOPFORGE_API_HOST = os.getenv("SHOPFORGE_API_HOST", "127.0.0.1")
SHOPFORGE_API_PORT = int(os.getenv("SHOPFORGE_API_PORT", "8787"))
SHOPFORGE_API_TOKEN = os.getenv("SHOPFORGE_API_TOKEN", "")

# Future integrations can read API keys from the environment.
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
TTS_API_KEY = os.getenv("TTS_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5.5-mini")
OPENAI_TTS_MODEL = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
OPENAI_TTS_VOICE = os.getenv("OPENAI_TTS_VOICE", "cedar")
OPENAI_TTS_INSTRUCTIONS = os.getenv(
    "OPENAI_TTS_INSTRUCTIONS",
    "Sound like a confident TikTok product reviewer: clear, energetic, trustworthy, and conversational. Keep it punchy, warm, and sales-friendly without sounding fake.",
)
