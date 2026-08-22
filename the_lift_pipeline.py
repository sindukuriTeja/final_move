"""
Little Super Claws — Episode: "The Lift"
Full episode pipeline with Runway Gen-4.5

8-scene episode based on the sample script "The Lift"
Characters: Anto (G-Crab), Decklan (Star Crab), Nessa (Purple Blob),
            Deirdre (Blue Alien), Gerald (Red Crab)
"""
import argparse
import json
import os
import subprocess
import time
import requests
import base64
import shutil
from pathlib import Path
from PIL import Image
from collections import deque
import numpy as np

from core.config import Config
from core.logger import Logger
from services.elevenlabs_service import ElevenLabsService
from services.runway_service import RunwayService
from services.composer_service import FilmComposer, _find_ffmpeg


STYLE_LOCK = (
    "Handmade Aardman-style plasticine claymation figure with visible fingerprint "
    "texture in the clay, in a real live-action Dublin street scene shot at ground "
    "level, macro photography scale, shallow depth of field, natural Irish daylight. "
    "Claws are orange-red/red-orange."
)

MOTION_STYLE = (
    "stop-motion claymation feel, no motion blur, animated on twos, "
    "frame-to-frame boiling, poses snap-and-hold, practical locked-off camera"
)


class TheLiftPipeline:
    """Pipeline for 'The Lift' episode of Little Super Claws."""

    VOICE_MAP = {
        "Anto": "IKne3meq5aSn9XLyUdCD",       # G-Crab voice
        "Decklan": "TX3LPaxmHKxFdv7VOQHJ",     # Star Crab voice
        "Nessa": "hpp4J3VqNfWAUOO0d1Us",       # Purple Blob voice
        "Deirdre": "cgSgspJ2msm6clMCkdW9",     # Blue Alien voice
        "Gerald": "SOYHLrjzK2X1ezoPC6cr",      # Red Crab voice
    }

    CHARACTERS = [
        {"name": "Anto", "color": "green", "image": "output/images/characters/single/G_Crab.png"},
        {"name": "Decklan", "color": "yellow", "image": "output/images/characters/single/Star_Crab.png"},
        {"name": "Nessa", "color": "purple", "image": "output/images/characters/single/Purple_Blob.png"},
        {"name": "Deirdre", "color": "blue", "image": "output/images/characters/single/Blue_Alien.png"},
        {"name": "Gerald", "color": "red", "image": "output/images/characters/single/Red_Crab.png"},
    ]

    # 8 scenes matching the script beats
    SCENES = [
        {
            "scene_number": 1,
            "beat": "COLD OPEN",
            "description": "OUT OF ORDER sign flapping, Anto stands alone staring at broken lift",
            "background_prompt": (
                "A broken estate lift entrance in a Dublin council estate courtyard, "
                "concrete walls, peeling paint, a hand-written OUT OF ORDER sign taped "
                "crooked over the lift doors flapping in the wind, ground-level macro shot, "
                "real photoreal Dublin with natural overcast Irish light, no people, "
                "wide cinematic shot, shallow depth of field"
            ),
            "motion_prompt": (
                f"A hand-written OUT OF ORDER sign taped crooked over a broken lift door "
                "flaps in the wind. A small green claymation superhero figure with a pink "
                "mohawk and sunglasses stands alone beneath it, chest-out, staring up at "
                "the lift like it's a mountain. {style}"
                .format(style=MOTION_STYLE)
            ),
            "characters_in_scene": ["Anto"],
            "character_positions": {
                "Anto": {"x": 500, "y": 480, "scale": 0.45},
            },
            "dialogue": [],
            "duration": 5,
        },
        {
            "scene_number": 2,
            "beat": "LAUNCH",
            "description": "Anto announces Phase Two, Decklan beside him with deck",
            "background_prompt": (
                "A broken estate lift motor housing visible through a gap in the panel, "
                "Dublin council estate courtyard, concrete and brick walls, ground-level "
                "macro photography, natural overcast Irish light, no people, cinematic shot"
            ),
            "motion_prompt": (
                f"A small green claymation superhero figure points at a broken lift motor "
                "housing with dramatic leader energy. Beside him, a small yellow claymation "
                "figure with stalk eyes grins and holds up a card deck, flipping past slides "
                "nobody asked for. Stop-motion feel, locked-off camera."
            ),
            "characters_in_scene": ["Anto", "Decklan"],
            "character_positions": {
                "Anto": {"x": 350, "y": 440, "scale": 0.35},
                "Decklan": {"x": 650, "y": 450, "scale": 0.33},
            },
            "dialogue": [
                {"speaker": "Anto", "text": "Right. Here's the plan. Phase two."},
                {"speaker": "Decklan", "text": "If I may — slide fourteen."},
            ],
            "duration": 5,
        },
        {
            "scene_number": 3,
            "beat": "ESCALATION 1",
            "description": "Nessa appears arms folded, flat delivery",
            "background_prompt": (
                "Dublin council estate courtyard with broken lift, wide shot showing "
                "concrete ground, brick walls, overcast sky, ground-level macro photography, "
                "natural Irish daylight, no people, cinematic composition"
            ),
            "motion_prompt": (
                f"A small purple claymation blob figure with a cape stands with arms folded, "
                "heavy-lidded and flat, looking at a broken lift motor. A green mohawk figure "
                "and yellow stalk-eyed figure stand beside it, looking at the motor. The purple "
                "figure uncrosses its arms — the first sign of engagement. Stop-motion feel, "
                "locked-off camera, poses snap and hold."
            ),
            "characters_in_scene": ["Anto", "Decklan", "Nessa"],
            "character_positions": {
                "Anto": {"x": 250, "y": 450, "scale": 0.30},
                "Decklan": {"x": 500, "y": 460, "scale": 0.28},
                "Nessa": {"x": 750, "y": 440, "scale": 0.32},
            },
            "dialogue": [
                {"speaker": "Nessa", "text": "That's not my problem."},
            ],
            "duration": 5,
        },
        {
            "scene_number": 4,
            "beat": "ESCALATION 2",
            "description": "They heave at the motor together, claw slips, Nessa yells SNAP",
            "background_prompt": (
                "Close-up of a broken lift motor housing on a Dublin council estate, "
                "rusty bolts and concrete bracket, ground-level macro photography, "
                "natural overcast Irish light, dramatic shadows, no people"
            ),
            "motion_prompt": (
                f"Multiple small claymation figures heave together at a broken motor housing. "
                "One orange-red claw slips clean off a bolt. The motor drops an inch and lands "
                "on the same crooked bracket. A purple claymation figure suddenly throws its "
                "head back in outrage — nothing actually breaks. Stop-motion feel, animated "
                "on twos, frame-to-frame boiling, locked-off camera."
            ),
            "characters_in_scene": ["Anto", "Decklan", "Nessa", "Deirdre"],
            "character_positions": {
                "Anto": {"x": 200, "y": 430, "scale": 0.27},
                "Decklan": {"x": 430, "y": 440, "scale": 0.25},
                "Nessa": {"x": 660, "y": 420, "scale": 0.28},
                "Deirdre": {"x": 890, "y": 450, "scale": 0.25},
            },
            "dialogue": [
                {"speaker": "Nessa", "text": "SNAP."},
            ],
            "duration": 5,
        },
        {
            "scene_number": 5,
            "beat": "TURN",
            "description": "Deirdre drifts in with philosophical quote about stairs",
            "background_prompt": (
                "Dublin council estate courtyard, wide shot with a painted staircase in "
                "the background, overcast natural light, ground-level macro photography, "
                "real photoreal Dublin, no people, cinematic composition"
            ),
            "motion_prompt": (
                f"A small blue claymation superhero figure with a red suit and yellow G emblem "
                "drifts into frame unhurried at roughly 60% speed, total serenity on its face. "
                "It speaks a profound quote about doors and stairs, then turns and walks off "
                "to find paint for a sign. The other claymation figures watch it go, then "
                "follow anyway. Stop-motion feel, locked-off camera."
            ),
            "characters_in_scene": ["Deirdre", "Anto"],
            "character_positions": {
                "Deirdre": {"x": 400, "y": 420, "scale": 0.38},
                "Anto": {"x": 800, "y": 460, "scale": 0.30},
            },
            "dialogue": [
                {"speaker": "Deirdre", "text": "The door that will not open was never a door. We don't need a lift. We need better stairs."},
            ],
            "duration": 5,
        },
        {
            "scene_number": 6,
            "beat": "EMOTIONAL FLOOR",
            "description": "Decklan looks at his irrelevant deck, quiet moment",
            "background_prompt": (
                "Dublin council estate courtyard ground level, concrete surface with "
                "scattered clay particles, shallow depth of field, natural overcast "
                "Irish light, cinematic macro photography, no people"
            ),
            "motion_prompt": (
                f"A small yellow claymation figure with stalk eyes looks down at a card deck "
                "in its claws. Its usual bright forward lean stalls for one beat — quiet, "
                "deflated. Then it picks itself up and moves on. Stop-motion feel, no motion "
                "blur, animated on twos, locked-off camera, emotional stillness."
            ),
            "characters_in_scene": ["Decklan"],
            "character_positions": {
                "Decklan": {"x": 500, "y": 430, "scale": 0.45},
            },
            "dialogue": [
                {"speaker": "Decklan", "text": "Slide fourteen was good though."},
            ],
            "duration": 5,
        },
        {
            "scene_number": 7,
            "beat": "BUTTON",
            "description": "Gerald arrives with EXPRESS STAIRS sign, takes credit",
            "background_prompt": (
                "Dublin council estate courtyard with a freshly painted EXPRESS STAIRS "
                "sign on the wall, a giant smartphone visible in the background filming, "
                "natural overcast Irish light, ground-level macro photography, no people, "
                "cinematic composition"
            ),
            "motion_prompt": (
                f"A small red claymation figure with spiky black hair arrives beside a freshly "
                "painted EXPRESS STAIRS sign, cape draped like a dressing gown, utterly "
                "unhurried. It turns into a giant phone camera with wounded grandeur and "
                "claims credit for something it did not do. Stop-motion feel, locked-off "
                "camera, poses snap and hold."
            ),
            "characters_in_scene": ["Gerald"],
            "character_positions": {
                "Gerald": {"x": 450, "y": 420, "scale": 0.42},
            },
            "dialogue": [
                {"speaker": "Gerald", "text": "Mine, from the start. Link in bio."},
            ],
            "duration": 5,
        },
        {
            "scene_number": 8,
            "beat": "TAG",
            "description": "Cut back to broken lift, OUT OF ORDER sign still flapping, claw scuff mark",
            "background_prompt": (
                "Close-up of the broken lift door in Dublin council estate, the hand-written "
                "OUT OF ORDER sign still taped crooked and flapping, a small orange-red "
                "claw-shaped scuff mark visible low on the door, ground-level macro "
                "photography, natural overcast Irish light, cinematic final shot"
            ),
            "motion_prompt": (
                f"A broken lift door with a hand-written OUT OF ORDER sign still flapping "
                "in the wind. Low on the door, one small orange-red claw-shaped scuff mark "
                "is visible — nobody cleaned it off, nobody will. The sign continues to flap. "
                "Stop-motion feel, locked-off camera, final tag shot."
            ),
            "characters_in_scene": [],
            "character_positions": {},
            "dialogue": [],
            "duration": 5,
        },
    ]

    def __init__(self, output_dir):
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.video_dir = self.output_dir / "real_videos"
        self.audio_dir = self.output_dir / "audio"
        self.bg_dir = self.output_dir / "backgrounds"
        self.start_frames_dir = self.output_dir / "start_frames"
        for d in [self.video_dir, self.audio_dir, self.bg_dir, self.start_frames_dir]:
            d.mkdir(exist_ok=True)

        self.logger = Logger("TheLiftPipeline", log_file=str(self.output_dir / "the_lift_pipeline.log"))
        self.elevenlabs = ElevenLabsService()
        self.runway = RunwayService()
        self.composer = FilmComposer()
        self.ffmpeg = self.composer.ffmpeg or _find_ffmpeg()
        self.nvidia_api_key = Config.NVIDIA_API_KEY

        # Resolve character image paths
        self.root = Path(__file__).resolve().parent
        for char in self.CHARACTERS:
            p = Path(char["image"])
            if not p.is_absolute():
                p = self.root / p
            char["image"] = str(p)

        # Build character lookup
        self.char_lookup = {c["name"]: c for c in self.CHARACTERS}

        self.logger.info("=" * 60)
        self.logger.info("  LITTLE SUPER CLAWS — THE LIFT")
        self.logger.info("=" * 60)
        self.logger.info(f"Scenes: {len(self.SCENES)}")
        self.logger.info(f"Output: {self.output_dir}")
        self.logger.info(f"Runway model: {self.runway.model}")
        self.logger.info(f"Voice map: {json.dumps(self.VOICE_MAP, indent=2)}")

    def _remove_gray_bg(self, img):
        """Remove light grey/white background from character image using flood-fill."""
        img_rgba = img.convert("RGBA")
        data = np.array(img_rgba)
        h, w = data.shape[:2]

        corners = [data[0, 0, :3], data[0, -1, :3], data[-1, 0, :3], data[-1, -1, :3]]
        bg_color = np.mean(corners, axis=0)

        mask = np.zeros((h, w), dtype=bool)
        queue = deque()
        for x in range(w):
            queue.append((0, x))
            queue.append((h - 1, x))
        for y in range(1, h - 1):
            queue.append((y, 0))
            queue.append((y, w - 1))

        while queue:
            y, x = queue.popleft()
            if mask[y, x]:
                continue
            pixel = data[y, x, :3]
            dist = np.sqrt(np.sum((pixel - bg_color) ** 2))
            if dist < 40:
                mask[y, x] = True
                if y > 0:
                    queue.append((y - 1, x))
                if y < h - 1:
                    queue.append((y + 1, x))
                if x > 0:
                    queue.append((y, x - 1))
                if x < w - 1:
                    queue.append((y, x + 1))

        data[mask, 3] = 0
        return Image.fromarray(data, "RGBA")

    def generate_background(self, prompt, scene_num):
        """Generate background via NVIDIA FLUX."""
        output_path = self.bg_dir / f"scene_{scene_num:03d}.png"
        if output_path.exists() and output_path.stat().st_size > 1000:
            self.logger.info(f"Scene {scene_num}: reusing existing background")
            return output_path

        headers = {
            "Authorization": f"Bearer {self.nvidia_api_key}",
            "Content-Type": "application/json",
        }
        url = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-dev"
        payload = {
            "prompt": prompt,
            "width": 1280,
            "height": 768,
            "seed": 100 + scene_num,
        }

        self.logger.info(f"Scene {scene_num}: generating background...")
        response = requests.post(url, headers=headers, json=payload, timeout=120)

        if response.status_code == 200:
            data = response.json()
            image_b64 = None

            # Format 1: artifacts[0].base64 (NVIDIA FLUX)
            items = data.get("artifacts")
            if isinstance(items, list) and items:
                image_b64 = items[0].get("base64")

            # Format 2: data[0].b64_json
            if not image_b64 and isinstance(data.get("data"), list) and data["data"]:
                image_b64 = data["data"][0].get("b64_json")

            # Format 3: top-level b64_json
            if not image_b64:
                image_b64 = data.get("b64_json")

            # Format 4: result.b64_json
            if not image_b64:
                image_b64 = data.get("result", {}).get("b64_json")

            if image_b64:
                output_path.write_bytes(base64.b64decode(image_b64))
                self.logger.info(f"  ✓ Background saved: {output_path}")
                return output_path
            else:
                self.logger.error(f"  ✗ No image in response: {list(data.keys())}")
        else:
            self.logger.error(f"  ✗ API error {response.status_code}")
        return None

    def create_start_frame(self, bg_path, scene_num, characters_in_scene, positions):
        """Create a start frame with the specified characters composited onto the background."""
        output_path = self.start_frames_dir / f"scene_{scene_num:03d}.png"

        if output_path.exists() and output_path.stat().st_size > 1000:
            self.logger.info(f"Scene {scene_num}: reusing existing start frame")
            return output_path

        self.logger.info(f"Scene {scene_num}: creating start frame with {len(characters_in_scene)} characters...")

        bg = Image.open(bg_path).resize((1280, 768)).convert("RGBA")
        frame = bg.copy()

        for char_name in characters_in_scene:
            char = self.char_lookup[char_name]
            raw_img = Image.open(char["image"])
            char_img = self._remove_gray_bg(raw_img)

            # Crop to content
            bbox = char_img.getbbox()
            if bbox:
                pad = 5
                char_img = char_img.crop((
                    max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                    min(char_img.width, bbox[2] + pad),
                    min(char_img.height, bbox[3] + pad)
                ))

            pos = positions[char_name]
            scale = pos["scale"]
            new_w = max(1, int(char_img.width * scale))
            new_h = max(1, int(char_img.height * scale))
            img_resized = char_img.resize((new_w, new_h), Image.LANCZOS)

            x = pos["x"]
            y = pos["y"]
            frame.paste(img_resized, (x, y), img_resized)
            self.logger.info(f"  {char_name}: placed at ({x}, {y}) size {new_w}x{new_h}")

        frame.convert("RGB").save(output_path, "PNG")
        self.logger.info(f"  ✓ Start frame saved: {output_path}")
        return output_path

    def generate_real_video(self, start_frame_path, motion_prompt, scene_num):
        """Send start frame to Runway Gen-4.5 for real video animation."""
        output_path = self.video_dir / f"scene_{scene_num:03d}.mp4"

        if output_path.exists() and output_path.stat().st_size > 1000:
            self.logger.info(f"Scene {scene_num}: reusing existing video")
            return output_path

        self.logger.info(f"Scene {scene_num}: generating video with Runway Gen-4.5...")
        self.logger.info(f"  Prompt: {motion_prompt[:120]}...")

        try:
            video_path = self.runway.generate_video(
                prompt=motion_prompt,
                image_path=start_frame_path,
                output_path=output_path,
                duration=5,
                retry=2,
                poll_interval=15,
            )
            if video_path and video_path.exists():
                self.logger.info(f"  ✓ Video saved: {video_path}")
                return video_path
        except Exception as e:
            self.logger.error(f"  ✗ Runway video generation failed: {e}")

        return None

    def generate_voice_audio(self):
        """Generate voice audio for all scenes with dialogue."""
        self.logger.info("Generating voice audio...")
        audio_paths = []

        for scene in self.SCENES:
            scene_num = scene["scene_number"]
            dialogue = scene.get("dialogue", [])

            if not dialogue:
                self.logger.info(f"Scene {scene_num}: no dialogue")
                audio_paths.append(None)
                continue

            self.logger.info(f"Scene {scene_num}: {len(dialogue)} dialogue lines")

            speaker_clips = []
            for line_num, line in enumerate(dialogue):
                speaker = line["speaker"]
                text = line["text"]
                voice_id = self.VOICE_MAP.get(speaker)

                if not voice_id:
                    self.logger.error(f"  ✗ No voice for speaker: {speaker}")
                    continue

                clip_path = self.audio_dir / f"scene_{scene_num:03d}_{line_num:02d}_{speaker}.wav"

                try:
                    raw_clip = clip_path.with_suffix(".source.mp3")
                    self.elevenlabs.generate_speech(
                        text=text,
                        output_path=raw_clip,
                        voice_id=voice_id,
                    )

                    subprocess.run(
                        [self.ffmpeg, "-y", "-i", str(raw_clip),
                         "-ar", "44100", "-ac", "2", str(clip_path)],
                        check=True, capture_output=True, text=True, timeout=30,
                    )
                    raw_clip.unlink(missing_ok=True)
                    speaker_clips.append(clip_path)
                    self.logger.info(f"  ✓ {speaker}: \"{text}\"")

                except Exception as e:
                    self.logger.error(f"  ✗ Failed for {speaker}: {e}")

            scene_audio = self.audio_dir / f"scene_{scene_num:03d}_voice.mp3"

            if speaker_clips:
                concat_list = self.audio_dir / f"scene_{scene_num:03d}_concat.txt"
                with open(concat_list, "w") as f:
                    for clip in speaker_clips:
                        f.write(f"file '{clip.resolve()}'\n")

                result = subprocess.run(
                    [self.ffmpeg, "-y", "-f", "concat", "-safe", "0",
                     "-i", str(concat_list), "-c:a", "libmp3lame",
                     "-b:a", "192k", str(scene_audio)],
                    capture_output=True, text=True, timeout=60,
                )
                concat_list.unlink(missing_ok=True)

                if result.returncode == 0:
                    self.logger.info(f"  ✓ Scene {scene_num} audio: {scene_audio}")
                    audio_paths.append(scene_audio)
                else:
                    self.logger.error(f"  ✗ Concat failed")
                    audio_paths.append(None)
            else:
                audio_paths.append(None)

        return audio_paths

    def compose_final_film(self, video_paths, audio_paths):
        """Merge all scenes into final film."""
        videos = [p for p in video_paths if p and Path(p).is_file()]
        audios = [p for p in audio_paths if p and Path(p).is_file()]

        if not videos:
            self.logger.error("No videos to compose!")
            return None

        self.logger.info(f"Merging {len(videos)} scene videos...")

        merged = self.composer.merge_videos(
            videos,
            self.output_dir / "film_no_audio.mp4",
            transitions=True,
            transition_duration=0.5,
        )

        audio = None
        if audios:
            audio = self.composer.mix_audio(
                audios,
                output_path=self.output_dir / "audio_mix.mp3",
            )

        final = self.composer.create_final_film(
            merged,
            audio,
            self.output_dir / "the_lift_final.mp4",
            add_credits=True,
            title="Little Super Claws — The Lift",
        )

        return final

    def run(self):
        """Run the full pipeline."""
        # STEP 1: Generate backgrounds
        self.logger.info("=" * 60)
        self.logger.info("  STEP 1: GENERATING BACKGROUNDS")
        self.logger.info("=" * 60)

        bg_paths = []
        for scene in self.SCENES:
            bg = self.generate_background(scene["background_prompt"], scene["scene_number"])
            bg_paths.append(bg)

        # STEP 2: Create start frames
        self.logger.info("=" * 60)
        self.logger.info("  STEP 2: CREATING START FRAMES")
        self.logger.info("=" * 60)

        start_frame_paths = []
        for i, scene in enumerate(self.SCENES):
            if bg_paths[i]:
                sf = self.create_start_frame(
                    bg_paths[i],
                    scene["scene_number"],
                    scene["characters_in_scene"],
                    scene["character_positions"],
                )
                start_frame_paths.append(sf)
            else:
                self.logger.error(f"Scene {scene['scene_number']}: no background, skipping")
                start_frame_paths.append(None)

        # STEP 3: Generate videos via Runway
        self.logger.info("=" * 60)
        self.logger.info("  STEP 3: GENERATING VIDEOS with Runway Gen-4.5")
        self.logger.info("=" * 60)

        video_paths = []
        for i, scene in enumerate(self.SCENES):
            if start_frame_paths[i]:
                video = self.generate_real_video(
                    start_frame_paths[i],
                    scene["motion_prompt"],
                    scene["scene_number"],
                )
                video_paths.append(video)
            else:
                self.logger.error(f"Scene {scene['scene_number']}: no start frame, skipping")
                video_paths.append(None)

        # STEP 4: Generate voice audio
        self.logger.info("=" * 60)
        self.logger.info("  STEP 4: GENERATING VOICE AUDIO")
        self.logger.info("=" * 60)

        audio_paths = self.generate_voice_audio()

        # STEP 5: Compose final film
        self.logger.info("=" * 60)
        self.logger.info("  STEP 5: COMPOSING FINAL FILM")
        self.logger.info("=" * 60)

        final = self.compose_final_film(video_paths, audio_paths)

        if final:
            self.logger.info("=" * 60)
            self.logger.info(f"  PIPELINE COMPLETE: {final}")
            self.logger.info("=" * 60)
            size = final.stat().st_size / 1024 / 1024
            self.logger.info(f"  Size: {size:.1f} MB")

        return final


def main():
    ap = argparse.ArgumentParser(description="Little Super Claws — The Lift Episode")
    ap.add_argument("--output", default=str(Config.FINAL_DIR).replace("final", "the_lift"))
    args = ap.parse_args()

    Config.validate()

    pipeline = TheLiftPipeline(args.output)
    result = pipeline.run()

    if result:
        print(f"\n🎬 The Lift episode: {result}")


if __name__ == "__main__":
    main()