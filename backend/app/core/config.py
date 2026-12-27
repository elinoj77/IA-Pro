
import os
from pathlib import Path

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parents[2]

# Charger les variables du fichier .env.
load_dotenv(BACKEND_DIR / ".env")


class Settings:
    APP_ENV = os.getenv("APP_ENV", "development")
    APP_VERSION = os.getenv("APP_VERSION", "1.0.26")

    # Configuration Supabase Auth.
    SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    SUPABASE_PUBLISHABLE_KEY = os.getenv(
        "SUPABASE_PUBLISHABLE_KEY",
        "",
    ).strip()

    # Configuration Groq : conversation et vision.
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()

    GROQ_CHAT_MODEL = os.getenv(
        "GROQ_CHAT_MODEL",
        "openai/gpt-oss-120b",
    )

    GROQ_VISION_MODEL = os.getenv(
        "GROQ_VISION_MODEL",
        "qwen/qwen3.8-27b",
    )

    GROQ_TIMEOUT = float(os.getenv("GROQ_TIMEOUT", "60"))

    # Configuration Cloudflare : génération d'images.
    CLOUDFLARE_ACCOUNT_ID = os.getenv(
        "CLOUDFLARE_ACCOUNT_ID",
        "",
    ).strip()

    CLOUDFLARE_API_TOKEN = os.getenv(
        "CLOUDFLARE_API_TOKEN",
        "",
    ).strip()

    CLOUDFLARE_IMAGE_MODEL = os.getenv(
        "CLOUDFLARE_IMAGE_MODEL",
        "@cf/black-forest-labs/flux-1-schnell",
    ).strip()

    CLOUDFLARE_TIMEOUT = float(
        os.getenv("CLOUDFLARE_TIMEOUT", "120")
    )


settings = Settings()
