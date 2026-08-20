"""
AI Film Studio - ElevenLabs Voice Generation Service

Uses ElevenLabs API for high-quality text-to-speech via Eleven v3 and other models.
Supports multiple voices, voice settings, and high-quality audio output.

Endpoint: https://api.elevenlabs.io/v1/text-to-speech/:voice_id
"""

import os
import shutil
import subprocess
import time
import requests
from pathlib import Path

from core.config import Config
from core.logger import logger


def _find_ffmpeg() -> str:
    """Find ffmpeg binary — prefer system ffmpeg, fall back to imageio_ffmpeg."""
    path = shutil.which("ffmpeg")
    if path:
        return path
    # Try imageio_ffmpeg bundled binary
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if Path(exe).exists():
            return exe
    except Exception:
        pass
    # Last resort: assume ffmpeg is on PATH (will raise a clear error if not)
    return "ffmpeg"


class ElevenLabsService:
    """ElevenLabs Voice Generation Service."""

    TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    VOICES_URL = "https://api.elevenlabs.io/v1/voices"

    def __init__(self):
        self.api_key = Config.ELEVENLABS_API_KEY
        self.model = Config.ELEVENLABS_VOICE_MODEL
        self.default_voice_id = Config.DEFAULT_VOICE_ID
        self.output_format = Config.ELEVENLABS_OUTPUT_FORMAT
        self.stability = Config.VOICE_STABILITY
        self.similarity = Config.VOICE_SIMILARITY
        self.style = Config.VOICE_STYLE
        self.headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        logger.voice(f"Initialized ElevenLabs service with model: {self.model}")

    def list_voices(self) -> list:
        """List available voices."""
        response = requests.get(self.VOICES_URL, headers=self.headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        voices = data.get("voices", [])
        logger.voice(f"Found {len(voices)} available voices")
        return voices

    def generate_speech(
        self,
        text: str,
        output_path: Path,
        voice_id: str = None,
        model_id: str = None,
        stability: float = None,
        similarity: float = None,
        style: float = None,
        retry: int = 3,
    ) -> Path:
        """
        Generate speech from text using ElevenLabs.

        Args:
            text: The text to convert to speech.
            output_path: Where to save the audio file.
            voice_id: Voice ID to use (defaults to config default).
            model_id: Model ID to use (defaults to config default).
            stability: Voice stability 0.0-1.0.
            similarity: Similarity enhancement 0.0-1.0.
            style: Style exaggeration 0.0-1.0.
            retry: Number of retries on failure.

        Returns:
            Path to the saved audio file.
        """
        voice_id = voice_id or self.default_voice_id
        model_id = model_id or self.model
        stability = stability if stability is not None else self.stability
        similarity = similarity if similarity is not None else self.similarity
        style = style if style is not None else self.style

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        payload = {
            "text": text,
            "model_id": model_id,
            "voice_settings": {
                "stability": stability,
                "similarity_boost": similarity,
                "style": style,
                "use_speaker_boost": True,
            },
        }

        url = self.TTS_URL.format(voice_id=voice_id)
        params = {"output_format": self.output_format}

        last_error = None
        for attempt in range(1, retry + 1):
            try:
                logger.voice(f"Generating speech (attempt {attempt}/{retry}): {text[:80]}...")

                response = requests.post(
                    url,
                    headers=self.headers,
                    json=payload,
                    params=params,
                    timeout=120,
                )

                if response.status_code == 200:
                    # Response is raw audio bytes
                    output_path.write_bytes(response.content)
                    logger.voice(f"✓ Audio saved to {output_path}")
                    return output_path

                elif response.status_code == 429:
                    wait_time = min(2 ** attempt * 5, 60)
                    logger.warn(f"Rate limited, waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                    continue
                else:
                    logger.error(f"ElevenLabs API error {response.status_code}: {response.text}")
                    last_error = response.raise_for_status()

            except requests.exceptions.Timeout:
                logger.error(f"Request timed out on attempt {attempt}")
                last_error = TimeoutError(f"Attempt {attempt} timed out")
                time.sleep(2 ** attempt)
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed: {e}")
                last_error = e
                time.sleep(2 ** attempt)

        raise RuntimeError(
            f"Failed to generate speech after {retry} attempts. "
            f"Last error: {last_error}"
        )

    def generate_scene_audio(self, scenes: list, output_dir: Path = None, voice_map: dict = None) -> list:
        """Generate one clip per dialogue line, then concatenate each scene.

        ``voice_map`` maps character names to ElevenLabs voice IDs.  A line spoken
        by ``All`` is rendered once for each mapped character in turn so the final
        call-and-response contains every assigned voice rather than a fallback.
        """
        output_dir = Path(output_dir or Config.AUDIO_DIR)
        output_dir.mkdir(parents=True, exist_ok=True)
        voice_map = voice_map or {}
        ffmpeg = os.getenv("FFMPEG_BINARY", "").strip() or _find_ffmpeg()
        audio_paths = []

        for index, scene in enumerate(scenes, 1):
            dialogue = scene.get("dialogue", [])
            if not dialogue:
                logger.warn(f"Scene {index} has no dialogue, skipping audio generation")
                audio_paths.append(None)
                continue
            logger.section(f"Scene {index}/{len(scenes)} - Multi-voice Generation")
            clips = []
            for line_index, line in enumerate(dialogue, 1):
                speaker, text = line.get("speaker", ""), line.get("text", "").strip()
                speakers = list(voice_map) if speaker == "All" else [speaker]
                if not text or not speakers:
                    continue
                for all_index, actual_speaker in enumerate(speakers, 1):
                    voice_id = voice_map.get(actual_speaker)
                    if not voice_id:
                        raise ValueError(f"No ElevenLabs voice ID for speaker '{actual_speaker}' in scene {index}")
                    safe_speaker = "".join(c if c.isalnum() else "_" for c in actual_speaker).strip("_")
                    suffix = f"_{all_index}" if speaker == "All" else ""
                    clip = output_dir / f"scene_{index:03d}_{line_index:02d}_{safe_speaker}{suffix}.wav"
                    raw_clip = clip.with_suffix(".source.mp3")
                    logger.info(f"{actual_speaker} ({voice_id}): {text}")
                    self.generate_speech(
                        text=text, output_path=raw_clip, voice_id=voice_id,
                        stability=scene.get("voice_stability"),
                        similarity=scene.get("voice_similarity"), style=scene.get("voice_style"),
                    )
                    # ElevenLabs is configured for MP3 output. Normalize each clip
                    # to real PCM WAV before concat, despite the requested WAV name.
                    subprocess.run([ffmpeg, "-y", "-i", str(raw_clip), "-ar", "44100", "-ac", "2", str(clip)],
                                   check=True, capture_output=True, text=True, timeout=120)
                    raw_clip.unlink(missing_ok=True)
                    clips.append(clip)
            if not clips:
                audio_paths.append(None)
                continue
            concat_list = output_dir / f"scene_{index:03d}.concat.txt"
            final_path = output_dir / f"scene_{index:03d}_voice.mp3"
            with concat_list.open("w", encoding="utf-8") as handle:
                for clip in clips:
                    handle.write(f"file '{clip.resolve()}'\n")
            try:
                subprocess.run(
                    [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
                     "-c:a", "libmp3lame", "-b:a", "192k", str(final_path)],
                    check=True, capture_output=True, text=True, timeout=300,
                )
            finally:
                concat_list.unlink(missing_ok=True)
            logger.voice(f"✓ Scene {index} multi-speaker audio saved to {final_path}")
            audio_paths.append(final_path)
        return audio_paths

    def generate_background_music_prompt(self, mood: str, genre: str = "cinematic") -> str:
        """
        Generate a prompt for background music (to be used with other services).

        Args:
            mood: The mood/atmosphere of the scene.
            genre: Music genre.

        Returns:
            A music generation prompt string.
        """
        return f"{genre} background music, {mood} atmosphere, instrumental, " \
               f"no vocals, cinematic, emotional, orchestral"