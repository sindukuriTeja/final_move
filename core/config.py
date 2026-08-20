"""
AI Film Studio - Core Configuration
Loads and validates all settings from config.env and environment variables.
"""

import os
import json
from pathlib import Path
from dotenv import load_dotenv

# Resolve paths
BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config.env"
ENV_PATH = BASE_DIR / ".env"

# Load .env first (secrets), then config.env (defaults)
load_dotenv(ENV_PATH)
load_dotenv(CONFIG_PATH)


class Config:
    """Central configuration for the AI Film Studio pipeline."""

    # --- API Keys ---
    NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY", "")
    RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY", "")
    ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")

    # --- Paths ---
    BASE_DIR = BASE_DIR
    OUTPUT_DIR = BASE_DIR / "output"
    IMAGES_DIR = OUTPUT_DIR / "images"
    VIDEOS_DIR = OUTPUT_DIR / "videos"
    AUDIO_DIR = OUTPUT_DIR / "audio"
    FINAL_DIR = OUTPUT_DIR / "final"

    # --- Image Generation (NVIDIA) ---
    NVIDIA_IMAGE_MODEL = os.getenv("NVIDIA_IMAGE_MODEL", "flux.1-dev")
    IMAGE_WIDTH = int(os.getenv("IMAGE_WIDTH", "1280"))
    IMAGE_HEIGHT = int(os.getenv("IMAGE_HEIGHT", "720"))

    # --- Video Generation (Runway) ---
    RUNWAY_VIDEO_MODEL = os.getenv("RUNWAY_VIDEO_MODEL", "gen4.5")
    VIDEO_RATIO = os.getenv("VIDEO_RATIO", "1280:720")
    DEFAULT_SCENE_DURATION = int(os.getenv("DEFAULT_SCENE_DURATION", "5"))

    # --- Voice (ElevenLabs) ---
    ELEVENLABS_VOICE_MODEL = os.getenv("ELEVENLABS_VOICE_MODEL", "eleven_multilingual_v2")
    DEFAULT_VOICE_ID = os.getenv("DEFAULT_VOICE_ID", "pNInz6obpgDQGcFmaJgB")
    ELEVENLABS_OUTPUT_FORMAT = os.getenv("ELEVENLABS_OUTPUT_FORMAT", "mp3_44100_192")
    VOICE_STABILITY = float(os.getenv("VOICE_STABILITY", "0.5"))
    VOICE_SIMILARITY = float(os.getenv("VOICE_SIMILARITY", "0.8"))
    VOICE_STYLE = float(os.getenv("VOICE_STYLE", "0.3"))

    # --- Output ---
    OUTPUT_FPS = int(os.getenv("OUTPUT_FPS", "24"))
    OUTPUT_WIDTH = int(os.getenv("OUTPUT_WIDTH", "1920"))
    OUTPUT_HEIGHT = int(os.getenv("OUTPUT_HEIGHT", "1080"))

    # --- API Endpoints ---
    NVIDIA_API_BASE = "https://integrate.api.nvidia.com/v1"
    RUNWAY_API_BASE = "https://api.dev.runwayml.com/v1"
    ELEVENLABS_API_BASE = "https://api.elevenlabs.io/v1"

    @classmethod
    def validate(cls):
        """Check that all required API keys are set."""
        missing = []
        if not cls.NVIDIA_API_KEY or cls.NVIDIA_API_KEY == "your_nvidia_api_key_here":
            missing.append("NVIDIA_API_KEY")
        if not cls.RUNWAY_API_KEY or cls.RUNWAY_API_KEY == "your_runway_api_key_here":
            missing.append("RUNWAY_API_KEY")
        if not cls.ELEVENLABS_API_KEY or cls.ELEVENLABS_API_KEY == "your_elevenlabs_api_key_here":
            missing.append("ELEVENLABS_API_KEY")

        if missing:
            raise ValueError(
                f"Missing API keys: {', '.join(missing)}\n"
                f"Please set them in .env or config.env file."
            )

        # Create output directories
        for d in [cls.OUTPUT_DIR, cls.IMAGES_DIR, cls.VIDEOS_DIR, cls.AUDIO_DIR, cls.FINAL_DIR]:
            d.mkdir(parents=True, exist_ok=True)

    @classmethod
    def to_dict(cls):
        """Export config as a dictionary for logging/debugging."""
        return {
            "nvidia_model": cls.NVIDIA_IMAGE_MODEL,
            "runway_model": cls.RUNWAY_VIDEO_MODEL,
            "elevenlabs_model": cls.ELEVENLABS_VOICE_MODEL,
            "voice_id": cls.DEFAULT_VOICE_ID,
            "output_fps": cls.OUTPUT_FPS,
            "output_resolution": f"{cls.OUTPUT_WIDTH}x{cls.OUTPUT_HEIGHT}",
        }