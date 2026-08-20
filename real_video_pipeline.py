"""
AI Film Studio - REAL VIDEO Pipeline with Runway Gen-4.5

This pipeline generates ACTUAL animated video using Runway Gen-4.5 image-to-video.
The composited scene (characters + Dublin background) is used as the starting frame,
and Runway animates it into real motion — characters running, camera movement, etc.

Pipeline:
1. Generate Dublin backgrounds via NVIDIA FLUX
2. Composite original characters onto backgrounds as starting frames
3. Send each starting frame to Runway Gen-4.5 for REAL video animation
4. Generate voice audio via ElevenLabs (consistent voices)
5. Merge all real videos into final film with dialogue
"""
import argparse
import json
import math
import os
import subprocess
import time
import requests
import base64
import shutil
from pathlib import Path
from PIL import Image

from core.config import Config
from core.logger import Logger
from services.elevenlabs_service import ElevenLabsService
from services.runway_service import RunwayService
from services.composer_service import FilmComposer, _find_ffmpeg


class RealVideoPipeline:
    """
    Pipeline that generates REAL animated video using Runway Gen-4.5.
    Characters are composited onto backgrounds, then Runway animates the scene.
    """

    # === 5 Characters with CONSISTENT voices ===
    VOICE_MAP = {
        "G-Crab": "IKne3meq5aSn9XLyUdCD",
        "Red Crab": "SOYHLrjzK2X1ezoPC6cr",
        "Purple Blob": "hpp4J3VqNfWAUOO0d1Us",
        "Blue Alien": "cgSgspJ2msm6clMCkdW9",
        "Star Crab": "TX3LPaxmHKxFdv7VOQHJ",
    }

    CHARACTERS = [
        {"name": "G-Crab", "color": "green", "front_pose": "output/images/characters/lineup/G_Crab.png"},
        {"name": "Red Crab", "color": "red", "front_pose": "output/images/characters/lineup/Red_Crab.png"},
        {"name": "Purple Blob", "color": "purple", "front_pose": "output/images/characters/lineup/Purple_Blob.png"},
        {"name": "Blue Alien", "color": "blue", "front_pose": "output/images/characters/lineup/Blue_Alien.png"},
        {"name": "Star Crab", "color": "yellow", "front_pose": "output/images/characters/lineup/Star_Crab.png"},
    ]

    SCENES = [
        {
            "scene_number": 1,
            "background_prompt": (
                "Empty cobblestone street in Dublin Ireland near Temple Bar, "
                "colorful Georgian buildings, wet pavement reflections, no people, "
                "wide cinematic shot, overcast Irish sky, dramatic lighting"
            ),
            "motion_prompt": (
                "A group of colorful cartoon creatures running together down a cobblestone "
                "street in Dublin, camera tracking alongside them, dynamic running motion, "
                "cinematic tracking shot, energetic movement"
            ),
            "description": "Group starts running together",
            "dialogue": [
                {"speaker": "G-Crab", "text": "Run slow! Everyone, run slow!"},
                {"speaker": "Red Crab", "text": "I can't keep up!"},
                {"speaker": "Star Crab", "text": "Come on team!"},
            ],
            "duration": 5,
        },
        {
            "scene_number": 2,
            "background_prompt": (
                "Temple Bar district in Dublin Ireland, narrow colorful street "
                "with pub fronts and warm window lights, no people, cinematic "
                "lighting, wet cobblestones, Irish atmosphere"
            ),
            "motion_prompt": (
                "Colorful cartoon creatures running through a narrow Dublin street "
                "past pubs with warm lights, camera follows them from behind, "
                "dynamic running motion, cinematic following shot"
            ),
            "description": "Running through Temple Bar",
            "dialogue": [
                {"speaker": "Purple Blob", "text": "Run slow! Please, run slow!"},
                {"speaker": "Blue Alien", "text": "We're doing great!"},
                {"speaker": "G-Crab", "text": "Keep the pace!"},
            ],
            "duration": 5,
        },
        {
            "scene_number": 3,
            "background_prompt": (
                "O'Connell Street in Dublin Ireland, wide boulevard with "
                "historic buildings and the Spire in distance, no people, "
                "cinematic lighting, overcast sky"
            ),
            "motion_prompt": (
                "Cartoon creatures running across a wide Dublin boulevard with the Spire "
                "monument visible, camera pans to follow, wide cinematic shot, "
                "dynamic running motion, sweeping camera movement"
            ),
            "description": "Running past the Spire",
            "dialogue": [
                {"speaker": "Purple Blob", "text": "Do you hear that?"},
                {"speaker": "Red Crab", "text": "Just keep running!"},
                {"speaker": "Star Crab", "text": "I don't see anything!"},
            ],
            "duration": 5,
        },
        {
            "scene_number": 4,
            "background_prompt": (
                "Grafton Street in Dublin Ireland, pedestrian shopping street "
                "with warm pub lights and market stalls, no people, cinematic "
                "lighting, evening atmosphere"
            ),
            "motion_prompt": (
                "Cartoon creatures running down a lively Dublin shopping street at dusk, "
                "warm lights from shops and pubs, camera tracks alongside, "
                "energetic running motion, cinematic evening atmosphere"
            ),
            "description": "Running through Grafton Street",
            "dialogue": [
                {"speaker": "Blue Alien", "text": "Run slow, buddy, run slow!"},
                {"speaker": "Star Crab", "text": "Yeah, run slow!"},
                {"speaker": "G-Crab", "text": "That's the plan!"},
            ],
            "duration": 5,
        },
        {
            "scene_number": 5,
            "background_prompt": (
                "Dublin Ireland cityscape with River Liffey and Ha'penny Bridge, "
                "wide shot, no people, cinematic golden hour lighting, "
                "beautiful Irish river scene"
            ),
            "motion_prompt": (
                "A group of colorful cartoon creatures running along the River Liffey in "
                "Dublin toward the camera, Ha'penny Bridge in background, golden hour "
                "lighting, epic cinematic shot, characters running with energy, "
                "beautiful river reflections"
            ),
            "description": "Epic group shot running toward camera",
            "dialogue": [
                {"speaker": "G-Crab", "text": "Everyone together, run slow!"},
                {"speaker": "Blue Alien", "text": "Run slow!"},
                {"speaker": "Purple Blob", "text": "Run slow!"},
                {"speaker": "Red Crab", "text": "Run slow!"},
                {"speaker": "Star Crab", "text": "Run slow!"},
            ],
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
        self.video_dir.mkdir(exist_ok=True)
        self.audio_dir.mkdir(exist_ok=True)
        self.bg_dir.mkdir(exist_ok=True)
        self.start_frames_dir.mkdir(exist_ok=True)

        self.logger = Logger("RealVideoPipeline", log_file=str(self.output_dir / "real_video_pipeline.log"))
        self.elevenlabs = ElevenLabsService()
        self.runway = RunwayService()
        self.composer = FilmComposer()
        self.ffmpeg = self.composer.ffmpeg or _find_ffmpeg()
        self.nvidia_api_key = Config.NVIDIA_API_KEY

        # Resolve character image paths
        self.root = Path(__file__).resolve().parent
        for char in self.CHARACTERS:
            p = Path(char["front_pose"])
            if not p.is_absolute():
                p = self.root / p
            char["front_pose"] = str(p)

        self.logger.info("=" * 60)
        self.logger.info("  REAL VIDEO PIPELINE with Runway Gen-4.5")
        self.logger.info("=" * 60)
        self.logger.info(f"Characters: {len(self.CHARACTERS)} original images")
        self.logger.info(f"Scenes: {len(self.SCENES)}")
        self.logger.info(f"Output: {self.output_dir}")
        self.logger.info(f"Runway model: {self.runway.model}")
        self.logger.info(f"Voice map: {json.dumps(self.VOICE_MAP, indent=2)}")

    # ---------------------------------------------------------------
    # STEP 1 - Generate Dublin backgrounds via NVIDIA FLUX
    # ---------------------------------------------------------------
    def generate_background(self, prompt, scene_num):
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
            "seed": 42 + scene_num,
        }

        self.logger.info(f"Scene {scene_num}: generating Dublin background...")
        response = requests.post(url, headers=headers, json=payload, timeout=120)

        if response.status_code == 200:
            data = response.json()
            image_b64 = None
            if isinstance(data.get("data"), list) and data["data"]:
                image_b64 = data["data"][0].get("b64_json")
            if not image_b64:
                image_b64 = data.get("b64_json")
            if not image_b64:
                image_b64 = data.get("result", {}).get("b64_json")
            if not image_b64:
                items = data.get("artifacts")
                if isinstance(items, list) and items:
                    image_b64 = items[0].get("base64")

            if image_b64:
                output_path.write_bytes(base64.b64decode(image_b64))
                self.logger.info(f"  ✓ Background saved: {output_path}")
                return output_path
            else:
                self.logger.error(f"  ✗ No image in response: {json.dumps(data)[:200]}")
        else:
            self.logger.error(f"  ✗ API error {response.status_code}: {response.text[:200]}")
        return None

    # ---------------------------------------------------------------
    # STEP 2 - Composite characters onto background as starting frame
    # ---------------------------------------------------------------
    def create_start_frame(self, bg_path, scene_num):
        """Create a single starting frame with all 5 characters composited onto the background."""
        output_path = self.start_frames_dir / f"scene_{scene_num:03d}.png"

        if output_path.exists() and output_path.stat().st_size > 1000:
            self.logger.info(f"Scene {scene_num}: reusing existing start frame")
            return output_path

        self.logger.info(f"Scene {scene_num}: creating start frame with 5 characters...")

        bg = Image.open(bg_path).resize((1280, 768)).convert("RGBA")
        frame = bg.copy()

        # Character positions - spread across the frame in a running formation
        positions = [
            {"x": 200, "y": 350, "scale": 0.30},  # G-Crab (front leader)
            {"x": 400, "y": 330, "scale": 0.28},  # Red Crab
            {"x": 550, "y": 370, "scale": 0.26},  # Purple Blob
            {"x": 300, "y": 360, "scale": 0.27},  # Blue Alien
            {"x": 480, "y": 380, "scale": 0.25},  # Star Crab
        ]

        for i, char in enumerate(self.CHARACTERS):
            img = Image.open(char["front_pose"]).convert("RGBA")
            scale = positions[i]["scale"]
            new_w = max(1, int(img.width * scale))
            new_h = max(1, int(img.height * scale))
            img_resized = img.resize((new_w, new_h), Image.LANCZOS)

            x = positions[i]["x"]
            y = positions[i]["y"]
            frame.paste(img_resized, (x, y), img_resized)
            self.logger.info(f"  {char['name']}: placed at ({x}, {y}) size {new_w}x{new_h}")

        frame.convert("RGB").save(output_path, "PNG")
        self.logger.info(f"  ✓ Start frame saved: {output_path}")
        return output_path

    # ---------------------------------------------------------------
    # STEP 3 - Generate REAL video via Runway Gen-4.5
    # ---------------------------------------------------------------
    def generate_real_video(self, start_frame_path, motion_prompt, scene_num):
        """Send the start frame to Runway Gen-4.5 for real video animation."""
        output_path = self.video_dir / f"scene_{scene_num:03d}.mp4"

        if output_path.exists() and output_path.stat().st_size > 1000:
            self.logger.info(f"Scene {scene_num}: reusing existing video")
            return output_path

        self.logger.info(f"Scene {scene_num}: generating REAL video with Runway Gen-4.5...")
        self.logger.info(f"  Motion prompt: {motion_prompt[:120]}...")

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
                self.logger.info(f"  ✓ Real video saved: {video_path}")
                return video_path
        except Exception as e:
            self.logger.error(f"  ✗ Runway video generation failed: {e}")

        return None

    # ---------------------------------------------------------------
    # STEP 4 - Generate voice audio (consistent voices)
    # ---------------------------------------------------------------
    def generate_voice_audio(self):
        self.logger.info("Generating voice audio (consistent voices per character)...")
        audio_paths = []

        for scene in self.SCENES:
            scene_num = scene["scene_number"]
            self.logger.info(f"Scene {scene_num}: {len(scene['dialogue'])} dialogue lines")

            speaker_clips = []
            for line_num, line in enumerate(scene["dialogue"]):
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
                    self.logger.info(f"  ✓ {speaker} ({voice_id[:8]}...): \"{text}\"")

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
                    self.logger.error(f"  ✗ Concat failed: {result.stderr[-200:]}")
                    audio_paths.append(None)
            else:
                self.logger.warn(f"  Scene {scene_num}: no audio clips")
                audio_paths.append(None)

        return audio_paths

    # ---------------------------------------------------------------
    # STEP 5 - Compose final film
    # ---------------------------------------------------------------
    def compose_final_film(self, video_paths, audio_paths):
        videos = [p for p in video_paths if p and Path(p).is_file()]
        audios = [p for p in audio_paths if p and Path(p).is_file()]

        if not videos:
            self.logger.error("No videos to compose!")
            return None

        self.logger.info(f"Merging {len(videos)} real scene videos with transitions...")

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
            self.output_dir / "real_final_film.mp4",
            add_credits=False,
            title="Dublin Run",
        )

        return final

    # ---------------------------------------------------------------
    # MAIN RUN
    # ---------------------------------------------------------------
    def run(self):
        # STEP 1: Generate backgrounds
        self.logger.info("=" * 60)
        self.logger.info("  STEP 1: GENERATING DUBLIN BACKGROUNDS")
        self.logger.info("=" * 60)

        bg_paths = []
        for scene in self.SCENES:
            bg = self.generate_background(scene["background_prompt"], scene["scene_number"])
            bg_paths.append(bg)

        # STEP 2: Create start frames (characters composited on backgrounds)
        self.logger.info("=" * 60)
        self.logger.info("  STEP 2: CREATING START FRAMES")
        self.logger.info("  (Original characters composited onto backgrounds)")
        self.logger.info("=" * 60)

        start_frame_paths = []
        for i, scene in enumerate(self.SCENES):
            if bg_paths[i]:
                sf = self.create_start_frame(bg_paths[i], scene["scene_number"])
                start_frame_paths.append(sf)
            else:
                self.logger.error(f"Scene {scene['scene_number']}: no background, skipping")
                start_frame_paths.append(None)

        # STEP 3: Generate REAL videos via Runway Gen-4.5
        self.logger.info("=" * 60)
        self.logger.info("  STEP 3: GENERATING REAL VIDEOS with Runway Gen-4.5")
        self.logger.info("  (Image-to-video: start frame -> animated video)")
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
        self.logger.info("  STEP 4: GENERATING VOICE AUDIO (CONSISTENT VOICES)")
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
    ap = argparse.ArgumentParser(description="AI Film Studio - Real Video Pipeline with Runway Gen-4.5")
    ap.add_argument("--output", default=str(Config.FINAL_DIR))
    args = ap.parse_args()

    Config.validate()

    pipeline = RealVideoPipeline(args.output)
    result = pipeline.run()

    if result:
        print(f"\n🎬 Final real video film: {result}")


if __name__ == "__main__":
    main()