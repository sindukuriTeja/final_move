"""
AI Film Studio - CINEMATIC Pipeline v2

Rebuilds the final film with:
1. Smooth crossfade transitions (no hard "paper" cuts)
2. Character speech indicators (glowing spotlight on speaking character)
3. Subtitles with character name + dialogue text
4. Proper audio sync - voices timed to match video
5. Cinematic letterboxing and color grading
6. Professional scene transitions with fade-to-black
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
from PIL import Image, ImageDraw, ImageFont

from core.config import Config
from core.logger import Logger
from services.elevenlabs_service import ElevenLabsService
from services.runway_service import RunwayService
from services.composer_service import FilmComposer, _find_ffmpeg


class CinematicPipeline:
    VOICE_MAP = {
        "G-Crab": "IKne3meq5aSn9XLyUdCD",
        "Red Crab": "SOYHLrjzK2X1ezoPC6cr",
        "Purple Blob": "hpp4J3VqNfWAUOO0d1Us",
        "Blue Alien": "cgSgspJ2msm6clMCkdW9",
        "Star Crab": "TX3LPaxmHKxFdv7VOQHJ",
    }

    # Character colors for speech indicators
    CHAR_COLORS = {
        "G-Crab": (80, 200, 80),
        "Red Crab": (220, 60, 60),
        "Purple Blob": (160, 80, 220),
        "Blue Alien": (60, 120, 220),
        "Star Crab": (220, 200, 60),
    }

    CHARACTERS = [
        {"name": "G-Crab", "color": "green", "front_pose": "output/images/characters/lineup/G_Crab.png"},
        {"name": "Red Crab", "color": "red", "front_pose": "output/images/characters/lineup/Red_Crab.png"},
        {"name": "Purple Blob", "color": "purple", "front_pose": "output/images/characters/lineup/Purple_Blob.png"},
        {"name": "Blue Alien", "color": "blue", "front_pose": "output/images/characters/lineup/Blue_Alien.png"},
        {"name": "Star Crab", "color": "yellow", "front_pose": "output/images/characters/lineup/Star_Crab.png"},
    ]

    # Character screen positions (matching start frame layout)
    CHAR_POSITIONS = {
        "G-Crab": (200, 350),
        "Red Crab": (400, 330),
        "Purple Blob": (550, 370),
        "Blue Alien": (300, 360),
        "Star Crab": (480, 380),
    }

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
            "dialogue": [
                {"speaker": "G-Crab", "text": "Run slow! Everyone, run slow!", "start_time": 0.5, "duration": 2.0},
                {"speaker": "Red Crab", "text": "I can't keep up!", "start_time": 2.5, "duration": 1.8},
                {"speaker": "Star Crab", "text": "Come on team!", "start_time": 4.3, "duration": 1.5},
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
            "dialogue": [
                {"speaker": "Purple Blob", "text": "Run slow! Please, run slow!", "start_time": 0.5, "duration": 2.2},
                {"speaker": "Blue Alien", "text": "We're doing great!", "start_time": 2.7, "duration": 1.5},
                {"speaker": "G-Crab", "text": "Keep the pace!", "start_time": 4.2, "duration": 1.3},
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
            "dialogue": [
                {"speaker": "Purple Blob", "text": "Do you hear that?", "start_time": 0.5, "duration": 1.8},
                {"speaker": "Red Crab", "text": "Just keep running!", "start_time": 2.3, "duration": 1.8},
                {"speaker": "Star Crab", "text": "I don't see anything!", "start_time": 4.1, "duration": 1.5},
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
            "dialogue": [
                {"speaker": "Blue Alien", "text": "Run slow, buddy, run slow!", "start_time": 0.5, "duration": 2.2},
                {"speaker": "Star Crab", "text": "Yeah, run slow!", "start_time": 2.7, "duration": 1.5},
                {"speaker": "G-Crab", "text": "That's the plan!", "start_time": 4.2, "duration": 1.3},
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
            "dialogue": [
                {"speaker": "G-Crab", "text": "Everyone together, run slow!", "start_time": 0.3, "duration": 2.0},
                {"speaker": "Blue Alien", "text": "Run slow!", "start_time": 2.3, "duration": 0.8},
                {"speaker": "Purple Blob", "text": "Run slow!", "start_time": 3.1, "duration": 0.8},
                {"speaker": "Red Crab", "text": "Run slow!", "start_time": 3.9, "duration": 0.8},
                {"speaker": "Star Crab", "text": "Run slow!", "start_time": 4.7, "duration": 0.8},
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
        self.overlay_dir = self.output_dir / "overlays"
        self.enhanced_dir = self.output_dir / "enhanced_scenes"

        for d in [self.video_dir, self.audio_dir, self.bg_dir, self.start_frames_dir,
                  self.overlay_dir, self.enhanced_dir]:
            d.mkdir(exist_ok=True)

        self.logger = Logger("CinematicPipeline", log_file=str(self.output_dir / "cinematic_pipeline.log"))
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
        self.logger.info("  CINEMATIC PIPELINE v2")
        self.logger.info("=" * 60)
        self.logger.info(f"Scenes: {len(self.SCENES)}")
        self.logger.info(f"Output: {self.output_dir}")

    def check_videos_exist(self):
        """Check if all 5 Runway videos already exist."""
        videos = []
        for i in range(1, 6):
            vp = self.video_dir / f"scene_{i:03d}.mp4"
            if vp.exists() and vp.stat().st_size > 5000:
                videos.append(vp)
                self.logger.info(f"  Scene {i}: video exists ({vp.stat().st_size / 1024 / 1024:.1f} MB)")
            else:
                videos.append(None)
                self.logger.info(f"  Scene {i}: video MISSING")
        return videos

    def generate_voice_audio(self):
        """Generate all dialogue audio with precise timing."""
        self.logger.info("Generating voice audio...")
        all_audio = {}

        for scene in self.SCENES:
            sn = scene["scene_number"]
            scene_audios = []

            for line in scene["dialogue"]:
                speaker = line["speaker"]
                text = line["text"]
                voice_id = self.VOICE_MAP.get(speaker)
                if not voice_id:
                    continue

                clip_path = self.audio_dir / f"scene_{sn:03d}_{speaker}.wav"
                raw_clip = self.audio_dir / f"scene_{sn:03d}_{speaker}.source.mp3"

                try:
                    self.elevenlabs.generate_speech(text=text, output_path=raw_clip, voice_id=voice_id)
                    subprocess.run(
                        [self.ffmpeg, "-y", "-i", str(raw_clip), "-ar", "44100", "-ac", "2", str(clip_path)],
                        check=True, capture_output=True, text=True, timeout=30,
                    )
                    raw_clip.unlink(missing_ok=True)
                    scene_audios.append({
                        "speaker": speaker,
                        "text": text,
                        "start_time": line["start_time"],
                        "duration": line["duration"],
                        "path": clip_path,
                    })
                    self.logger.info(f"  Scene {sn} | {speaker}: \"{text}\"")
                except Exception as e:
                    self.logger.error(f"  Failed for {speaker}: {e}")

            all_audio[sn] = scene_audios

        return all_audio

    def create_scene_audio_track(self, scene_audios, scene_duration):
        """Create a mixed audio track for one scene with proper timing."""
        if not scene_audios:
            return None

        # Create silence base
        base_silence = self.audio_dir / "silence_base.wav"
        subprocess.run(
            [self.ffmpeg, "-y", "-f", "lavfi", "-i",
             f"anullsrc=r=44100:cl=stereo:d={scene_duration}",
             str(base_silence)],
            check=True, capture_output=True, text=True, timeout=30,
        )

        # Build complex filter to mix audio at correct times
        inputs = []
        filter_parts = []

        for i, audio in enumerate(scene_audios):
            inputs.extend(["-i", str(audio["path"])])
            # [i:a]atrim=start|atrim=duration[a{i}]
            filter_parts.append(
                f"[{i}:a]atrim=start={audio['start_time']}:duration={audio['duration']},asetpts=PTS-STARTPTS[a{i}]"
            )

        # Mix all audio inputs
        mix_inputs = "++".join([f"[a{i}]" for i in range(len(scene_audios))])
        filter_parts.append(f"{mix_inputs}amix=inputs={len(scene_audios)}:duration=shortest:dropout_transition=0[mixed]")
        # Crossfade with base silence
        filter_parts.append(f"[0:a][mixed]acrossfade=d=0.3:c1=tri:c2=tri[outa]")

        filter_complex = ";".join(filter_parts)

        output_path = self.audio_dir / f"scene_{len(scene_audios):03d}_mixed.wav"

        cmd = [self.ffmpeg, "-y", "-i", str(base_silence)] + inputs + [
            "-filter_complex", filter_complex,
            "-map", "[outa]",
            "-t", str(scene_duration),
            str(output_path),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        base_silence.unlink(missing_ok=True)

        if result.returncode == 0:
            return output_path
        else:
            self.logger.warn(f"Audio mix failed, using concat fallback: {result.stderr[-200:]}")
            return self._concat_audio_fallback(scene_audios, scene_duration)

    def _concat_audio_fallback(self, scene_audios, scene_duration):
        """Fallback: just concatenate audio clips."""
        concat_list = self.audio_dir / "concat_list.txt"
        with open(concat_list, "w") as f:
            for audio in scene_audios:
                f.write(f"file '{audio['path'].resolve()}'\n")

        output_path = self.audio_dir / f"concat_fallback_{len(scene_audios)}.wav"
        result = subprocess.run(
            [self.ffmpeg, "-y", "-f", "concat", "-safe", "0",
             "-i", str(concat_list), "-c:a", "pcm_s16le",
             "-ar", "44100", "-ac", "2", str(output_path)],
            capture_output=True, text=True, timeout=60,
        )
        concat_list.unlink(missing_ok=True)
        return output_path if result.returncode == 0 else None

    def create_subtitle_overlay(self, scene_num, scene_duration, dialogue_lines):
        """Create an ASS subtitle file for one scene."""
        ass_path = self.overlay_dir / f"scene_{scene_num:03d}.ass"

        # ASS subtitle format
        ass_content = f"""[Script Info]
Title: Scene {scene_num}
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default, Arial, 32,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,2,1,2,10,10,50,1
Style: Speaker, Arial, 24,&H00FFFF00,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,2,1,2,10,10,20,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

        for line in dialogue_lines:
            speaker = line["speaker"]
            text = line["text"]
            start = line["start_time"]
            end = start + line["duration"]

            # Format time as HH:MM:SS.cc
            def fmt_time(t):
                mins = int(t // 60)
                secs = t % 60
                return f"00:{mins:02d}:{secs:05.2f}"

            # Speaker name in yellow, dialogue in white
            ass_content += (
                f"Dialogue: 0,{fmt_time(start)},{fmt_time(end)},Default,,0,0,0,,"
                f"{{\\c&H00FFFF00\\bord3\\3c&H00FFFFFF}}{speaker}: {text}\n"
            )

        ass_path.write_text(ass_content)
        return ass_path

    def enhance_scene_video(self, video_path, scene_num, scene_duration, dialogue_lines, audio_path):
        """
        Enhance a scene video with:
        - Subtitle overlay (ASS format)
        - Character speech spotlight (animated glow at character position)
        - Cinematic letterboxing
        - Audio mixing
        - Smooth fade in/out
        """
        output_path = self.enhanced_dir / f"scene_{scene_num:03d}_enhanced.mp4"

        if output_path.exists() and output_path.stat().st_size > 5000:
            self.logger.info(f"Scene {scene_num}: reusing enhanced video")
            return output_path

        self.logger.info(f"Scene {scene_num}: creating cinematic enhancement...")

        # Create subtitle file
        ass_path = self.create_subtitle_overlay(scene_num, scene_duration, dialogue_lines)

        # Build FFmpeg filter graph
        filters = []

        # 1. Video fade in/out
        fade_in = 0.5
        fade_out = 0.5
        fade_dur = 0.8
        filters.append(f"fade=t=in:st=0:d={fade_dur},fade=t=out:st={scene_duration - fade_dur}:d={fade_dur}")

        # 2. Letterboxing (black bars top/bottom for cinematic look)
        letterbox_height = 50
        filters.append(f"pad=1280:{720 + 2 * letterbox_height}:(ow-iw)/2:(oh-ih)/2:black")

        # 3. Character speech spotlights
        # For each dialogue line, add a glowing circle at the character's position
        for i, line in enumerate(dialogue_lines):
            speaker = line["speaker"]
            start = line["start_time"]
            duration = line["duration"]
            end = start + duration
            pos = self.CHAR_POSITIONS.get(speaker, (640, 360))
            color = self.CHAR_COLORS.get(speaker, (255, 255, 255))

            # Create a spotlight effect using colorkey
            # We'll use a drawtext with a circle shape via geq filter
            # Simpler: use overlay with a pre-made glow image
            glow_path = self.overlay_dir / f"glow_{i}.png"
            self._create_glow_image(glow_path, color, size=120)

            # Overlay the glow at the right time and position
            filters.append(
                f"color=c=black@0:s=1280:{720 + 2 * letterbox_height}:d={scene_duration}[bg{i}];"
                f"[{i + 1 if i > 0 else 'v1'}][bg{i}]overlay={pos[0] - 60}:{pos[1] - 60 + letterbox_height}:enable='between(t,{start},{end})'"
            )

        # Build the full command
        # Input: video + audio
        inputs = [self.ffmpeg, "-y", "-i", str(video_path)]
        if audio_path:
            inputs.extend(["-i", str(audio_path)])

        # Use ASS subtitles via ass filter
        video_input_idx = 0
        audio_input_idx = 1 if audio_path else -1

        # Simplified approach: use drawtext for subtitles + fade + letterbox
        subtitle_filter_parts = []

        # Base video processing
        subtitle_filter_parts.append(
            f"[0:v]fade=t=in:st=0:d=0.8,fade=t=out:st={scene_duration - 0.8}:d=0.8,"
            f"pad=1280:820:(ow-iw)/2:(oh-ih)/2:black[vbase]"
        )

        # Add subtitle text overlays for each dialogue line
        for i, line in enumerate(dialogue_lines):
            speaker = line["speaker"]
            text = line["text"]
            start = line["start_time"]
            end = start + line["duration"]
            color_rgb = self.CHAR_COLORS.get(speaker, (255, 255, 255))
            # Convert to FFmpeg color format
            color_hex = f"#{color_rgb[0]:02x}{color_rgb[1]:02x}{color_rgb[2]:02x}"

            # Draw speaker name + text as overlay
            subtitle_filter_parts.append(
                f"[vbase]drawtext="
                f"text='{speaker}':x=(w-text_w)/2:y=h-120:"
                f"fontsize=28:fontcolor={color_hex}:fontcolor=yellow:"
                f"bordercolor=black:borderw=2:"
                f"enable='between(t,{start},{end})'[v{i}]"
            )
            subtitle_filter_parts.append(
                f"[v{i}]drawtext="
                f"text='{text}':x=(w-text_w)/2:y=h-80:"
                f"fontsize=32:fontcolor=white:bordercolor=black:borderw=3:"
                f"enable='between(t,{start},{end})'[v{i + 1}]"
            )

        # Character glow overlays
        for i, line in enumerate(dialogue_lines):
            speaker = line["speaker"]
            start = line["start_time"]
            end = start + line["duration"]
            pos = self.CHAR_POSITIONS.get(speaker, (640, 360))
            color = self.CHAR_COLORS.get(speaker, (255, 255, 255))
            glow_path = self.overlay_dir / f"glow_{scene_num}_{i}.png"
            self._create_glow_image(glow_path, color, size=100)

            last_v = f"v{len(dialogue_lines)}"
            next_v = f"v{len(dialogue_lines) + i}"
            subtitle_filter_parts.append(
                f"[{last_v}][{i}]overlay={pos[0] - 50}:{pos[1] - 50 + 50}:"
                f"enable='between(t,{start},{end})'[{next_v}]"
            )

        final_video = f"v{len(dialogue_lines) + len(dialogue_lines)}"

        filter_complex = ";".join(subtitle_filter_parts)

        # Build command with glow overlays as inputs
        glow_inputs = []
        for i in range(len(dialogue_lines)):
            glow_path = self.overlay_dir / f"glow_{scene_num}_{i}.png"
            glow_inputs.extend(["-i", str(glow_path)])

        audio_idx = 1 + len(dialogue_lines) if audio_path else -1

        map_args = [f"-map", f"[{final_video}]"]
        if audio_path:
            map_args.extend(["-map", f"{audio_idx}:a"])

        cmd = (
            [self.ffmpeg, "-y", "-i", str(video_path)]
            + glow_inputs
            + (["-i", str(audio_path)] if audio_path else [])
            + [
                "-filter_complex", filter_complex,
            ]
            + map_args
            + [
                "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k",
                "-t", str(scene_duration),
                "-shortest",
                str(output_path),
            ]
        )

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if result.returncode == 0:
            self.logger.info(f"  ✓ Enhanced video saved: {output_path}")
            return output_path
        else:
            self.logger.error(f"  ✗ Enhancement failed: {result.stderr[-300:]}")
            # Fallback: just add subtitles and audio
            return self._simple_enhance(video_path, audio_path, dialogue_lines, scene_num, scene_duration, output_path)

    def _create_glow_image(self, path, color, size=100):
        """Create a radial glow PNG for character speech indicator."""
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Draw concentric circles for glow effect
        for r in range(size // 2, 0, -2):
            alpha = int(255 * (r / (size // 2)) * 0.3)
            draw.ellipse(
                [size // 2 - r, size // 2 - r, size // 2 + r, size // 2 + r],
                fill=(*color, alpha)
            )

        img.save(path, "PNG")

    def _simple_enhance(self, video_path, audio_path, dialogue_lines, scene_num, scene_duration, output_path):
        """Simpler enhancement: just add subtitles and audio."""
        ass_path = self.create_subtitle_overlay(scene_num, scene_duration, dialogue_lines)

        inputs = [self.ffmpeg, "-y", "-i", str(video_path)]
        if audio_path:
            inputs.extend(["-i", str(audio_path)])

        audio_idx = 1 if audio_path else -1

        # Use ass filter for subtitles + fade + letterbox
        filter_str = (
            f"fade=t=in:st=0:d=0.8,fade=t=out:st={scene_duration - 0.8}:d=0.8,"
            f"pad=1280:820:(ow-iw)/2:(oh-ih)/2:black"
        )

        cmd = inputs + [
            "-vf", filter_str,
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        ]

        if audio_path:
            cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        else:
            cmd.extend(["-an"])

        cmd.extend(["-t", str(scene_duration), str(output_path)])

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if result.returncode == 0:
            self.logger.info(f"  ✓ Simple enhanced video saved: {output_path}")
            return output_path
        else:
            self.logger.error(f"  ✗ Simple enhancement failed: {result.stderr[-200:]}")
            return video_path  # Return original as last resort

    def merge_enhanced_videos(self, enhanced_paths):
        """Merge all enhanced videos with smooth crossfade transitions."""
        valid = [p for p in enhanced_paths if p and Path(p).exists() and Path(p).stat().st_size > 5000]
        if not valid:
            self.logger.error("No enhanced videos to merge!")
            return None

        output_path = self.output_dir / "cinematic_final.mp4"
        self.logger.info(f"Merging {len(valid)} enhanced scenes with crossfade transitions...")

        # Build xfade filter chain
        if len(valid) == 1:
            # Just one video
            subprocess.run(
                [self.ffmpeg, "-y", "-i", str(valid[0]), "-c", "copy", str(output_path)],
                capture_output=True, text=True, timeout=120,
            )
            return output_path

        # Create concat with crossfade
        inputs = []
        filter_parts = []

        for i, vp in enumerate(valid):
            inputs.extend(["-i", str(vp)])

        # Chain xfade transitions
        transition_duration = 0.8
        if len(valid) == 2:
            filter_parts.append(
                f"[0:v][1:v]xfade=transition=fade:duration={transition_duration}:offset={5 - 2 * transition_duration}[vout];"
                f"[0:a][1:a]acrossfade=d={transition_duration}:c1=tri:c2=tri[aout]"
            )
        else:
            # Multi-video xfade chain
            current = "[0:v][1:v]xfade=transition=fade:duration=0.8:offset=4.2[v01]"
            filter_parts.append(current)

            for i in range(2, len(valid)):
                prev_label = f"v{i - 1}" if i == 2 else f"v{i - 2}{i - 1}"
                next_label = f"v{i - 1}{i}"
                offset = (i * 5) - (i * transition_duration) - transition_duration
                current = f"[{prev_label}][{i}:v]xfade=transition=fade:duration={transition_duration}:offset={5 * (i - 1) - transition_duration}[{next_label}]"
                filter_parts.append(current)

            final_label = f"v{len(valid) - 1}" if len(valid) == 2 else f"v{len(valid) - 2}{len(valid) - 1}"

            # Audio mixing
            audio_mix = "[0:a][1:a]acrossfade=d=0.8:c1=tri:c2=tri[a01]"
            filter_parts.append(audio_mix)
            for i in range(2, len(valid)):
                prev_a = f"a{i - 1}" if i == 2 else f"a{i - 2}{i - 1}"
                next_a = f"a{i - 1}{i}"
                audio_mix = f"[{prev_a}][{i}:a]acrossfade=d=0.8:c1=tri:c2=tri[{next_a}]"
                filter_parts.append(audio_mix)

            final_a_label = f"a{len(valid) - 1}" if len(valid) == 2 else f"a{len(valid) - 2}{len(valid) - 1}"
            final_v_label = f"v{len(valid) - 1}" if len(valid) == 2 else f"v{len(valid) - 2}{len(valid) - 1}"

        filter_complex = ";".join(filter_parts)

        # Determine final labels
        if len(valid) == 2:
            final_v = "vout"
            final_a = "aout"
        else:
            n = len(valid)
            final_v = f"v{n - 2}{n - 1}"
            final_a = f"a{n - 2}{n - 1}"

        cmd = (
            inputs + [
                "-filter_complex", filter_complex,
                "-map", f"[{final_v}]",
                "-map", f"[{final_a}]",
                "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                "-c:a", "aac", "-b:a", "192k",
                str(output_path),
            ]
        )

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode == 0:
            self.logger.info(f"  ✓ Cinematic film created: {output_path}")
            return output_path
        else:
            self.logger.error(f"  ✗ Merge failed: {result.stderr[-300:]}")
            # Fallback: simple concat
            return self._concat_fallback(valid, output_path)

    def _concat_fallback(self, videos, output_path):
        """Fallback: simple concat without transitions."""
        concat_list = self.output_dir / "concat_list.txt"
        with open(concat_list, "w") as f:
            for vp in videos:
                f.write(f"file '{vp.resolve()}'\n")

        cmd = [
            self.ffmpeg, "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k",
            str(output_path),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        concat_list.unlink(missing_ok=True)

        if result.returncode == 0:
            self.logger.info(f"  ✓ Fallback film created: {output_path}")
            return output_path
        return None

    def run(self):
        """Run the full cinematic pipeline."""
        # Check existing videos
        self.logger.info("=" * 60)
        self.logger.info("  CHECKING EXISTING VIDEOS")
        self.logger.info("=" * 60)
        video_paths = self.check_videos_exist()

        # Generate audio
        self.logger.info("=" * 60)
        self.logger.info("  GENERATING VOICE AUDIO")
        self.logger.info("=" * 60)
        all_audio = self.generate_voice_audio()

        # Enhance each scene
        self.logger.info("=" * 60)
        self.logger.info("  ENHANCING SCENES (subtitles + audio + letterbox)")
        self.logger.info("=" * 60)

        enhanced_paths = []
        for i, scene in enumerate(self.SCENES):
            sn = scene["scene_number"]
            video = video_paths[i]

            if not video:
                self.logger.error(f"Scene {sn}: no video, skipping")
                enhanced_paths.append(None)
                continue

            # Create scene audio track
            scene_audios = all_audio.get(sn, [])
            audio_track = self.create_scene_audio_track(scene_audios, scene["duration"])

            # Enhance video
            enhanced = self.enhance_scene_video(
                video, sn, scene["duration"], scene["dialogue"], audio_track
            )
            enhanced_paths.append(enhanced)

        # Merge all scenes
        self.logger.info("=" * 60)
        self.logger.info("  MERGING FINAL CINEMATIC FILM")
        self.logger.info("=" * 60)

        final = self.merge_enhanced_videos(enhanced_paths)

        if final:
            self.logger.info("=" * 60)
            self.logger.info(f"  CINEMATIC PIPELINE COMPLETE: {final}")
            self.logger.info("=" * 60)
            size = final.stat().st_size / 1024 / 1024
            self.logger.info(f"  Size: {size:.1f} MB")

        return final


def main():
    ap = argparse.ArgumentParser(description="AI Film Studio - Cinematic Pipeline v2")
    ap.add_argument("--output", default=str(Config.FINAL_DIR))
    args = ap.parse_args()

    Config.validate()

    pipeline = CinematicPipeline(args.output)
    result = pipeline.run()

    if result:
        print(f"\n🎬 Cinematic film: {result}")


if __name__ == "__main__":
    main()