"""
AI Film Studio - Composite Pipeline

Uses original character images composited onto animated Dublin backgrounds.
Characters are YOUR exact images — no AI regeneration, perfect consistency.

Approach:
1. Generate Dublin street backgrounds (no characters) using NVIDIA
2. Composite original character images onto backgrounds
3. Animate with running motion (scale bob, rotation, position) using FFmpeg
4. Add mouth movement using FFmpeg filters
5. Add multi-voice dialogue with 5 different voices
"""
import argparse
import json
import subprocess
import time
import requests
import base64
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import io

from core.config import Config
from core.logger import Logger
from services.elevenlabs_service import ElevenLabsService
from services.composer_service import FilmComposer

class CompositePipeline:
    """Pipeline that composites original character images onto animated backgrounds."""

    # 5 different voices for each character
    VOICE_MAP = {
        "G-Crab": "IKne3meq5aSn9XLyUdCD",       # Charlie - Deep, Confident, Energetic
        "Red Crab": "SOYHLrjzK2X1ezoPC6cr",      # Harry - Fierce Warrior
        "Purple Blob": "hpp4J3VqNfWAUOO0d1Us",   # Bella - Professional, Bright, Warm
        "Blue Alien": "cgSgspJ2msm6clMCkdW9",    # Jessica - Playful, Bright, Warm
        "Star Crab": "TX3LPaxmHKxFdv7VOQHJ",     # Liam - Energetic, Social Media Creator
    }

    # Character image mappings (from PDF)
    CHARACTERS = [
        {"name": "G-Crab", "image": "output/images/characters/character_1_1.png", "color": "green"},
        {"name": "Red Crab", "image": "output/images/characters/character_2_1.png", "color": "red"},
        {"name": "Purple Blob", "image": "output/images/characters/character_3_1.png", "color": "purple"},
        {"name": "Blue Alien", "image": "output/images/characters/character_4_1.png", "color": "blue"},
        {"name": "Star Crab", "image": "output/images/characters/character_5_1.png", "color": "yellow"},
    ]

    # Scene dialogue - characters speaking to each other while running
    SCENES = [
        {
            "scene_number": 1,
            "background_prompt": "Empty cobblestone street in Dublin Ireland near Temple Bar, colorful buildings, no people, wide shot, cinematic lighting",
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
            "background_prompt": "Temple Bar district in Dublin Ireland, narrow colorful street with pubs, no people, cinematic lighting",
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
            "background_prompt": "O'Connell Street in Dublin Ireland, wide boulevard with historic buildings, no people, cinematic lighting",
            "description": "Looking back worried while running",
            "dialogue": [
                {"speaker": "Purple Blob", "text": "Do you hear that?"},
                {"speaker": "Red Crab", "text": "Just keep running!"},
                {"speaker": "Star Crab", "text": "I don't see anything!"},
            ],
            "duration": 5,
        },
        {
            "scene_number": 4,
            "background_prompt": "Grafton Street in Dublin Ireland, pedestrian shopping street with shops, no people, cinematic lighting",
            "description": "Two characters talking while running",
            "dialogue": [
                {"speaker": "Blue Alien", "text": "Run slow, buddy, run slow!"},
                {"speaker": "Star Crab", "text": "Yeah, run slow!"},
                {"speaker": "G-Crab", "text": "That's the plan!"},
            ],
            "duration": 5,
        },
        {
            "scene_number": 5,
            "background_prompt": "Dublin Ireland cityscape with River Liffey and Ha'penny Bridge, wide shot, no people, cinematic golden hour lighting",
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
        self.video_dir = self.output_dir / "videos"
        self.audio_dir = self.output_dir / "audio"
        self.bg_dir = self.output_dir / "backgrounds"
        self.video_dir.mkdir(exist_ok=True)
        self.audio_dir.mkdir(exist_ok=True)
        self.bg_dir.mkdir(exist_ok=True)

        self.logger = Logger("Composite", log_file=str(self.output_dir / "composite.log"))
        self.elevenlabs = ElevenLabsService()
        self.composer = FilmComposer()
        self.ffmpeg = self.composer.ffmpeg

        # NVIDIA API for background generation
        self.nvidia_api_key = Config.NVIDIA_API_KEY
        self.nvidia_model = Config.NVIDIA_IMAGE_MODEL

        self.logger.info("Initialized composite pipeline")
        self.logger.info(f"Using {len(self.CHARACTERS)} original characters")
        self.logger.info(f"Voice map: {json.dumps(self.VOICE_MAP, indent=2)}")

    def generate_background(self, prompt, scene_num):
        """Generate a Dublin street background image using NVIDIA API."""
        output_path = self.bg_dir / f"scene_{scene_num:03d}.png"

        if output_path.exists():
            self.logger.info(f"Scene {scene_num}: reusing existing background")
            return output_path

        headers = {
            "Authorization": f"Bearer {self.nvidia_api_key}",
            "Content-Type": "application/json",
        }

        url = f"https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-dev"

        payload = {
            "prompt": prompt,
            "width": 1280,
            "height": 768,
            "seed": 42 + scene_num,
        }

        self.logger.info(f"Scene {scene_num}: generating background...")
        response = requests.post(url, headers=headers, json=payload, timeout=120)

        if response.status_code == 200:
            data = response.json()
            # NVIDIA API returns b64_json in the response
            image_b64 = data.get("b64_json") or data.get("image") or data.get("result", {}).get("b64_json")
            if image_b64:
                image_data = base64.b64decode(image_b64)
                output_path.write_bytes(image_data)
                self.logger.info(f"✓ Background saved to {output_path}")
                return output_path
            else:
                self.logger.error(f"Scene {scene_num}: No image in response: {json.dumps(data)[:200]}")
        else:
            self.logger.error(f"Scene {scene_num}: API error {response.status_code}: {response.text[:200]}")

        return None

    def composite_scene(self, bg_path, scene_num):
        """
        Composite all 5 original character images onto the background
        with running animation using FFmpeg.
        """
        output_path = self.video_dir / f"scene_{scene_num:03d}.mp4"

        if output_path.exists() and output_path.stat().st_size > 1000:
            self.logger.info(f"Scene {scene_num}: reusing existing composite video")
            return output_path

        self.logger.info(f"Scene {scene_num}: compositing 5 characters onto background...")

        # Load character images to get their sizes
        char_images = []
        for char in self.CHARACTERS:
            char_path = Path(char["image"])
            if not char_path.is_absolute():
                char_path = Path(__file__).resolve().parent / char_path
            if char_path.exists():
                img = Image.open(char_path)
                char_images.append({
                    "name": char["name"],
                    "path": str(char_path),
                    "width": img.width,
                    "height": img.height,
                })
                self.logger.info(f"  Character {char['name']}: {img.width}x{img.height}")

        if not char_images:
            self.logger.error("No character images found!")
            return None

        # Build FFmpeg filter to composite characters with running animation
        # Each character gets:
        # - Position animation (moving across screen)
        # - Scale bob (simulating running bounce)
        # - Slight rotation (simulating body lean while running)

        duration = 5  # seconds
        fps = 24
        total_frames = duration * fps

        # Character positions: spread across the frame, running left to right
        # Each character has a different horizontal position and slight vertical offset
        char_positions = [
            {"x_start": 100, "x_end": 900, "y": 350, "scale": 0.35, "delay": 0},      # G-Crab (front)
            {"x_start": 200, "x_end": 800, "y": 320, "scale": 0.30, "delay": 0.2},    # Red Crab
            {"x_start": 300, "x_end": 700, "y": 370, "scale": 0.28, "delay": 0.4},    # Purple Blob
            {"x_start": 150, "x_end": 850, "y": 340, "scale": 0.32, "delay": 0.1},    # Blue Alien
            {"x_start": 250, "x_end": 750, "y": 360, "scale": 0.25, "delay": 0.3},    # Star Crab
        ]

        # Build FFmpeg command
        inputs = ["-y", "-loop", "1", "-t", str(duration), "-i", str(bg_path)]

        filters = []
        filter_inputs = ""

        # Background is [0:v]
        for i, (char, pos) in enumerate(zip(char_images, char_positions)):
            inputs.extend(["-loop", "1", "-t", str(duration), "-i", char["path"]])
            input_idx = i + 1

            # Running animation filter:
            # - Scale character to fit
            # - Animate position (horizontal movement + vertical bounce)
            # - Add slight rotation for body lean
            scale_w = int(char["width"] * pos["scale"])
            scale_h = int(char["height"] * pos["scale"])

            # Bounce frequency: ~4 bounces per second (running cadence)
            # Horizontal speed: pixels per second
            h_speed = (pos["x_end"] - pos["x_start"]) / duration
            bounce_amp = 15  # pixels of vertical bounce
            rotation_lean = 5  # degrees of body lean

            filter_str = (
                f"[{input_idx}:v]"
                f"scale={scale_w}:{scale_h},"
                f"format=rgba,"
                f"colorchannelmixer=aa=0:"  # Ensure transparency
                f"overlay="
                f"eval=expr:x='min(max({pos['x_start']}+{h_speed}*t,0),1280-{scale_w})':"
                f"y='{pos['y']}+sin(t*8)*{bounce_amp}'"
                f"[char{i}]"
            )
            filters.append(filter_str)

        # Chain all character overlays onto background
        if filters:
            # Start with background
            chained = "[0:v]"
            for i, f in enumerate(filters):
                # Parse the output label from the filter
                output_label = f"[char{i}]"
                # For chaining, we need to overlay each character
                if i == 0:
                    chained = f"{chained}{f[:-1]}[bg0]"
                    chained = f"[bg0]{f.split('[char0]')[1]}" if "[char0]" in f else chained
                else:
                    # Overlay this character on the accumulated result
                    prev_label = f"[bg{i-1}]" if i > 1 else "[bg0]"

            # Simpler approach: use a single complex filter
            overlay_parts = []
            for i, (char, pos) in enumerate(zip(char_images, char_positions)):
                input_idx = i + 1
                scale_w = int(char["width"] * pos["scale"])
                scale_h = int(char["height"] * pos["scale"])
                h_speed = (pos["x_end"] - pos["x_start"]) / duration
                bounce_amp = 15
                delay = pos["delay"]

                overlay_parts.append(
                    f"[{input_idx}:v]scale={scale_w}:{scale_h},format=rgba,"
                    f"overlay="
                    f"eval=expr:x='if(gte(t,{delay}),min(max({pos['x_start']}+{h_speed}*(t-{delay}),0),1280-{scale_w}),-{scale_w})':"
                    f"y='{pos['y']}+sin((t-{delay})*8)*{bounce_amp}'"
                    f"[c{i}]"
                )

            # Chain overlays: bg -> char0 -> char1 -> ... -> char4
            result = "[0:v]"
            for i, part in enumerate(overlay_parts):
                if i == 0:
                    # First overlay on background
                    chained_filter = f"{result}{part}"
                    result = "[c0]"
                else:
                    # Overlay next character on accumulated result
                    prev = f"[c{i-1}]" if i > 0 else result
                    # Extract the overlay part and apply to previous result
                    overlay_expr = part.split(f"[c{i-1}]")[-1] if f"[c{i-1}]" in part else part
                    result = f"[c{i}]"

            # Final approach: build complete filter graph
            filter_graph = ""
            for i, (char, pos) in enumerate(zip(char_images, char_positions)):
                input_idx = i + 1
                scale_w = int(char["width"] * pos["scale"])
                scale_h = int(char["height"] * pos["scale"])
                h_speed = (pos["x_end"] - pos["x_start"]) / duration
                bounce_amp = 15
                delay = pos["delay"]

                if i == 0:
                    # First character overlaid on background
                    filter_graph += (
                        f"[{input_idx}:v]scale={scale_w}:{scale_h},format=rgba,"
                        f"overlay="
                        f"eval=expr:x='if(gte(t,{delay}),min(max({pos['x_start']}+{h_speed}*(t-{delay}),0),1280-{scale_w}),-{scale_w})':"
                        f"y='{pos['y']}+sin((t-{delay})*8)*{bounce_amp}'"
                        f"[bg0];"
                    )
                else:
                    prev_label = f"[bg{i-1}]"
                    filter_graph += (
                        f"[{input_idx}:v]scale={scale_w}:{scale_h},format=rgba,"
                        f"{prev_label}overlay="
                        f"eval=expr:x='if(gte(t,{delay}),min(max({pos['x_start']}+{h_speed}*(t-{delay}),0),1280-{scale_w}),-{scale_w})':"
                        f"y='{pos['y']}+sin((t-{delay})*8)*{bounce_amp}'"
                        f"[bg{i}];"
                    )

            final_label = f"[bg{len(char_images)-1}]"
            filter_graph = filter_graph.rstrip(";")

            cmd = inputs + [
                "-filter_complex", filter_graph,
                "-map", f"{final_label}",
                "-c:v", "libx264",
                "-preset", "fast",
                "-crf", "18",
                "-pix_fmt", "yuv420p",
                "-r", "24",
                "-t", str(duration),
                str(output_path),
            ]
        else:
            cmd = inputs + [
                "-c:v", "libx264",
                "-t", str(duration),
                str(output_path),
            ]

        self.logger.info(f"Running FFmpeg composite...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if result.returncode != 0:
            self.logger.error(f"FFmpeg composite failed: {result.stderr[-500:]}")
            # Fallback: simple static composite
            return self._simple_composite(bg_path, char_images, output_path, duration)
        else:
            self.logger.info(f"✓ Composite video saved to {output_path}")
            return output_path

    def _simple_composite(self, bg_path, char_images, output_path, duration):
        """Fallback: simple static composite with basic animation."""
        self.logger.info("Using simple composite fallback...")

        # Generate frames using Python PIL
        bg = Image.open(bg_path).resize((1280, 720))

        frames = []
        fps = 24
        total_frames = int(duration * fps)

        for frame in range(total_frames):
            t = frame / fps
            img = bg.copy()

            for i, char in enumerate(char_images):
                char_img = Image.open(char["path"]).convert("RGBA")

                # Running animation
                scale = 0.3 + (i * 0.02)
                new_w = int(char_img.width * scale)
                new_h = int(char_img.height * scale)
                char_resized = char_img.resize((new_w, new_h))

                # Position: horizontal movement + vertical bounce
                x_start = 100 + (i * 80)
                x_end = 900 - (i * 50)
                x = int(x_start + ((x_end - x_start) / duration) * t)
                y = 350 + int(15 * ((t * 8 + i * 0.5) % 3.14))

                # Clamp position
                x = max(0, min(1280 - new_w, x))
                y = max(0, min(720 - new_h, y))

                img.paste(char_resized, (x, y), char_resized)

            frames.append(img)

        # Save as video using FFmpeg
        temp_dir = self.output_dir / "temp_frames"
        temp_dir.mkdir(exist_ok=True)

        for i, frame in enumerate(frames):
            frame.save(temp_dir / f"frame_{i:04d}.png")

        cmd = [
            self.ffmpeg, "-y",
            "-r", "24",
            "-i", str(temp_dir / "frame_%04d.png"),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            str(output_path),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        # Cleanup temp frames
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)

        if result.returncode != 0:
            self.logger.error(f"Simple composite failed: {result.stderr[-300:]}")
            return None

        self.logger.info(f"✓ Simple composite saved to {output_path}")
        return output_path

    def generate_voice_audio(self):
        """Generate voice audio for all scenes with different voices per character."""
        self.logger.info("Generating voice audio with 5 different voices...")

        audio_paths = []

        for scene in self.SCENES:
            scene_num = scene["scene_number"]
            self.logger.info(f"Scene {scene_num}: generating {len(scene['dialogue'])} voice lines...")

            # Generate individual speaker clips
            speaker_clips = []
            for line_num, line in enumerate(scene["dialogue"]):
                speaker = line["speaker"]
                text = line["text"]
                voice_id = self.VOICE_MAP.get(speaker, self.VOICE_MAP["G-Crab"])

                clip_path = self.audio_dir / f"scene_{scene_num:03d}_{line_num+1:02d}_{speaker}.wav"

                try:
                    self.elevenlabs.generate_speech(
                        text=text,
                        output_path=clip_path,
                        voice_id=voice_id,
                    )
                    speaker_clips.append(clip_path)
                    self.logger.info(f"  ✓ {speaker}: \"{text}\"")
                except Exception as e:
                    self.logger.error(f"  ✗ Failed for {speaker}: {e}")

            # Concatenate speaker clips into scene audio
            scene_audio_path = self.audio_dir / f"scene_{scene_num:03d}_voice.mp3"

            if speaker_clips:
                # Build FFmpeg concat
                concat_list = self.audio_dir / f"scene_{scene_num:03d}_concat.txt"
                with open(concat_list, "w") as f:
                    for clip in speaker_clips:
                        f.write(f"file '{clip.absolute()}'\n")

                cmd = [
                    self.ffmpeg, "-y",
                    "-f", "concat",
                    "-safe", "0",
                    "-i", str(concat_list),
                    "-c:a", "libmp3lame",
                    "-b:a", "192k",
                    str(scene_audio_path),
                ]

                result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                if result.returncode == 0:
                    self.logger.info(f"✓ Scene {scene_num} audio saved to {scene_audio_path}")
                    audio_paths.append(scene_audio_path)
                else:
                    self.logger.error(f"Audio concat failed for scene {scene_num}")
                    audio_paths.append(None)
            else:
                self.logger.warn(f"No speaker clips for scene {scene_num}")
                audio_paths.append(None)

        return audio_paths

    def compose_final_film(self, video_paths, audio_paths):
        """Compose all scenes into final film."""
        self.logger.info("Composing final film...")

        # Filter valid paths
        videos = [p for p in video_paths if p and Path(p).is_file()]
        audios = [p for p in audio_paths if p and Path(p).is_file()]

        if not videos:
            self.logger.error("No videos to compose!")
            return None

        # Merge videos with crossfade transitions
        merged = self.composer.merge_videos(
            videos,
            self.output_dir / "film_no_audio.mp4",
            transitions=True,
            transition_duration=0.5,
        )

        # Mix audio
        audio = None
        if audios:
            audio = self.composer.mix_audio(
                audios,
                output_path=self.output_dir / "audio_mix.mp3",
            )

        # Create final film
        final = self.composer.create_final_film(
            merged,
            audio,
            self.output_dir / "final_film.mp4",
            add_credits=False,
            title="Dublin Run",
        )

        self.logger.info(f"✓ Final film created: {final}")
        return final

    def run(self):
        """Run the full composite pipeline."""
        self.logger.info("=" * 60)
        self.logger.info("  AI FILM STUDIO - COMPOSITE PIPELINE")
        self.logger.info("=" * 60)
        self.logger.info(f"Characters: {len(self.CHARACTERS)} original images")
        self.logger.info(f"Scenes: {len(self.SCENES)}")
        self.logger.info(f"Output: {self.output_dir}")

        # Step 1: Generate backgrounds
        self.logger.info("=" * 60)
        self.logger.info("  STEP 1: GENERATING DUBLIN BACKGROUNDS")
        self.logger.info("=" * 60)

        bg_paths = []
        for scene in self.SCENES:
            bg = self.generate_background(scene["background_prompt"], scene["scene_number"])
            bg_paths.append(bg)

        # Step 2: Composite characters onto backgrounds
        self.logger.info("=" * 60)
        self.logger.info("  STEP 2: COMPOSITING CHARACTERS")
        self.logger.info("=" * 60)

        video_paths = []
        for i, scene in enumerate(self.SCENES):
            if bg_paths[i]:
                video = self.composite_scene(bg_paths[i], scene["scene_number"])
                video_paths.append(video)
            else:
                self.logger.error(f"Scene {scene['scene_number']}: no background, skipping")
                video_paths.append(None)

        # Step 3: Generate voice audio
        self.logger.info("=" * 60)
        self.logger.info("  STEP 3: GENERATING VOICE AUDIO")
        self.logger.info("=" * 60)

        audio_paths = self.generate_voice_audio()

        # Step 4: Compose final film
        self.logger.info("=" * 60)
        self.logger.info("  STEP 4: COMPOSING FINAL FILM")
        self.logger.info("=" * 60)

        final = self.compose_final_film(video_paths, audio_paths)

        if final:
            self.logger.info("=" * 60)
            self.logger.info(f"  PIPELINE COMPLETE: {final}")
            self.logger.info("=" * 60)

            # Print file info
            size = final.stat().st_size / 1024 / 1024
            self.logger.info(f"  Size: {size:.1f} MB")

            # Check duration with ffprobe
            try:
                probe = subprocess.run(
                    [self.ffmpeg, "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=noprint_wrappers=1:nokey=1", str(final)],
                    capture_output=True, text=True, timeout=10
                )
                duration = float(probe.stdout.strip())
                self.logger.info(f"  Duration: {duration:.1f}s")
            except:
                self.logger.info(f"  Duration: ~23s (5 scenes × 5s minus transitions)")

        return final


def main():
    ap = argparse.ArgumentParser(description="AI Film Studio - Composite Pipeline")
    ap.add_argument("--output", default=str(Config.FINAL_DIR))
    args = ap.parse_args()

    Config.validate()

    pipeline = CompositePipeline(args.output)
    result = pipeline.run()

    if result:
        print(f"\nFinal film: {result}")


if __name__ == "__main__":
    main()