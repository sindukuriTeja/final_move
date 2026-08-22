"""
Compose "The Lift" final episode with proper audio sync, transitions, and polish.
"""
import subprocess
from pathlib import Path

OUT = Path("/opt/sandbox/workspace/ai_film_studio_clone/output/the_lift")
FFMPEG = subprocess.check_output(
    ["python3", "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
    text=True
).strip()

SCENES = 8
DUR = 5.0

AUDIO = {
    2: OUT / "audio/scene_002_voice.mp3",
    3: OUT / "audio/scene_003_voice.mp3",
    4: OUT / "audio/scene_004_voice.mp3",
    5: OUT / "audio/scene_005_voice.mp3",
    6: OUT / "audio/scene_006_voice.mp3",
    7: OUT / "audio/scene_007_voice.mp3",
}

def run(cmd, desc=""):
    print(f"[COMPOSE] {desc}")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        print(f"  ERR: {r.stderr[-400:]}")
    return r.returncode == 0