"""
AI Film Studio - Film Composer

Handles video/audio composition using FFmpeg:
- Merging scene videos sequentially
- Mixing voice audio with background tracks
- Adding transitions between scenes
- Creating the final rendered film
"""

import json
import subprocess
import shutil
from pathlib import Path
from typing import Optional

from core.config import Config
from core.logger import logger


def _find_ffmpeg() -> Optional[str]:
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
    return None


def _find_ffprobe() -> Optional[str]:
    """Find ffprobe binary — prefer system ffprobe, fall back to imageio_ffmpeg."""
    path = shutil.which("ffprobe")
    if path:
        return path
    # Try imageio_ffmpeg bundled binary
    try:
        import imageio_ffmpeg
        base = Path(imageio_ffmpeg.get_ffmpeg_exe()).with_name("ffprobe-linux-x86_64-v7.0.2")
        if base.exists():
            return str(base)
        # Try generic name
        base2 = Path(imageio_ffmpeg.get_ffmpeg_exe()).parent / "ffprobe-linux-x86_64-v7.0.2"
        if base2.exists():
            return str(base2)
    except Exception:
        pass
    return None


class FilmComposer:
    """Composes the final film from generated scenes."""

    def __init__(self):
        self.output_fps = Config.OUTPUT_FPS
        self.output_width = Config.OUTPUT_WIDTH
        self.output_height = Config.OUTPUT_HEIGHT
        self.final_dir = Config.FINAL_DIR
        self.final_dir.mkdir(parents=True, exist_ok=True)

        # Check FFmpeg availability
        self.ffmpeg = _find_ffmpeg()
        self.ffprobe = _find_ffprobe()
        if self.ffmpeg:
            logger.compose(f"Found FFmpeg: {self.ffmpeg}")
        else:
            logger.warn("FFmpeg not found - composition features will be limited")

    def get_video_duration(self, video_path: Path) -> float:
        """Get the duration of a video file in seconds."""
        if not self.ffprobe or not video_path.exists():
            return Config.DEFAULT_SCENE_DURATION

        cmd = [
            self.ffprobe,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            str(video_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            return float(data["format"]["duration"])
        return Config.DEFAULT_SCENE_DURATION

    def get_audio_duration(self, audio_path: Path) -> float:
        """Get the duration of an audio file in seconds."""
        if not self.ffprobe or not audio_path.exists():
            return 0.0

        cmd = [
            self.ffprobe,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            str(audio_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            return float(data["format"]["duration"])
        return 0.0

    def create_concat_list(self, video_paths: list, output_file: Path) -> Path:
        """Create an FFmpeg concat demuxer file."""
        concat_path = self.final_dir / "concat_list.txt"
        with open(concat_path, "w") as f:
            for path in video_paths:
                if path and Path(path).exists():
                    f.write(f"file '{Path(path).resolve()}'\n")
        return concat_path

    def merge_videos(
        self,
        video_paths: list,
        output_path: Path = None,
        transitions: bool = True,
        transition_duration: float = 0.5,
    ) -> Path:
        """
        Merge multiple scene videos into a single film.

        Args:
            video_paths: List of paths to scene video files.
            output_path: Output file path.
            transitions: Whether to add crossfade transitions.
            transition_duration: Duration of each transition in seconds.

        Returns:
            Path to the merged video.
        """
        output_path = output_path or self.final_dir / "film_no_audio.mp4"
        output_path = Path(output_path)

        # Filter valid video paths
        valid_paths = [p for p in video_paths if p and Path(p).exists()]
        if not valid_paths:
            raise ValueError("No valid video files to merge")

        logger.compose(f"Merging {len(valid_paths)} scene videos...")

        if len(valid_paths) == 1:
            # Just copy the single video
            subprocess.run(
                [self.ffmpeg, "-y", "-i", str(valid_paths[0]), "-c", "copy", str(output_path)],
                check=True, capture_output=True, timeout=120,
            )
            logger.compose(f"✓ Single video copied to {output_path}")
            return output_path

        if not transitions:
            # Simple concat
            concat_list = self.create_concat_list(valid_paths, output_path)
            cmd = [
                self.ffmpeg, "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_list),
                "-c", "copy",
                str(output_path),
            ]
        else:
            # Crossfade merge using xfade filter
            cmd = self._build_xfade_command(valid_paths, transition_duration, output_path)

        subprocess.run(cmd, check=True, capture_output=True, timeout=600)
        logger.compose(f"✓ Videos merged to {output_path}")
        return output_path

    def _build_xfade_command(self, video_paths: list, transition_duration: float, output_path: Path) -> list:
        """Build FFmpeg command with xfade transitions between scenes."""
        n = len(video_paths)
        if n == 1:
            return [self.ffmpeg, "-y", "-i", str(video_paths[0]), "-c", "copy", str(output_path)]

        inputs = []
        for path in video_paths:
            inputs.extend(["-i", str(path)])

        if n == 2:
            offset = self.get_video_duration(Path(video_paths[0])) - transition_duration
            filter_str = f"[0:v][1:v]xfade=transition=fade:duration={transition_duration}:offset={offset:.1f}[vout]"
        else:
            # Chain xfade for multiple videos using intermediate labels
            filter_parts = []
            # First xfade: [0:v][1:v] -> [v0]
            offset = self.get_video_duration(Path(video_paths[0])) - transition_duration
            filter_parts.append(
                f"[0:v][1:v]xfade=transition=fade:duration={transition_duration}:offset={offset:.1f}[v0]"
            )
            # Subsequent xfades: [v{i-1}][i+1:v] -> [vi]
            cumulative = self.get_video_duration(Path(video_paths[0])) + self.get_video_duration(Path(video_paths[1])) - transition_duration
            for i in range(2, n):
                prev_label = f"v{i-2}"
                cur_label = f"v{i-1}"
                # Offset = cumulative duration up to this point minus transition
                offset = cumulative - transition_duration
                if i == n - 1:
                    # Last one outputs to [vout]
                    filter_parts.append(
                        f"[{prev_label}][{i}:v]xfade=transition=fade:duration={transition_duration}:offset={offset:.1f}[vout]"
                    )
                else:
                    filter_parts.append(
                        f"[{prev_label}][{i}:v]xfade=transition=fade:duration={transition_duration}:offset={offset:.1f}[{cur_label}]"
                    )
                cumulative += self.get_video_duration(Path(video_paths[i])) - transition_duration

            filter_str = ",".join(filter_parts)

        cmd = [self.ffmpeg, "-y"] + inputs + [
            "-filter_complex", filter_str,
            "-map", "[vout]",
            "-c:v", "libx264",
            # Runway clips are already encoded; ultrafast keeps the transition
            # render practical while retaining a high-quality CRF output.
            "-preset", "ultrafast",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            str(output_path),
        ]

        return cmd

    def mix_audio(
        self,
        voice_paths: list,
        music_path: Path = None,
        sfx_paths: list = None,
        output_path: Path = None,
        music_volume: float = 0.3,
        voice_volume: float = 1.0,
    ) -> Path:
        """
        Mix voice audio tracks (and optional music/SFX) into a single audio track.

        Args:
            voice_paths: List of paths to voice audio files (one per scene).
            music_path: Optional background music file.
            sfx_paths: Optional list of sound effect files.
            output_path: Output audio file path.
            music_volume: Background music volume (0.0-1.0).
            voice_volume: Voice volume (0.0-1.0).

        Returns:
            Path to the mixed audio file.
        """
        output_path = output_path or self.final_dir / "audio_mix.mp3"
        output_path = Path(output_path)

        # Preserve scene order and make every timeline slot exactly five seconds.
        # apad alone is insufficient because a long dialogue could overrun into the
        # next scene, so apad is followed by atrim for each input.
        scene_duration = float(Config.DEFAULT_SCENE_DURATION)
        ordered_voices = [Path(p) if p and Path(p).exists() else None for p in voice_paths]
        valid_voices = [p for p in ordered_voices if p]
        if not valid_voices:
            logger.warn("No voice audio files to mix")
            return None
        output_path.parent.mkdir(parents=True, exist_ok=True)
        logger.compose(f"Building a {len(ordered_voices)}-scene padded dialogue timeline...")

        if not music_path and not sfx_paths:
            inputs, filters, labels = [], [], []
            for index, voice in enumerate(ordered_voices):
                if voice:
                    inputs.extend(["-i", str(voice)])
                    filters.append(f"[{len(labels)}:a]apad,atrim=duration={scene_duration:.3f},asetpts=N/SR/TB[a{index}]")
                else:
                    # A missing scene gets deliberate silence, retaining sync.
                    inputs.extend(["-f", "lavfi", "-t", f"{scene_duration:.3f}", "-i", "anullsrc=r=44100:cl=stereo"])
                    filters.append(f"[{len(labels)}:a]atrim=duration={scene_duration:.3f},asetpts=N/SR/TB[a{index}]")
                labels.append(f"[a{index}]")
            filters.append(f"{''.join(labels)}concat=n={len(labels)}:v=0:a=1[aout]")
            subprocess.run(
                [self.ffmpeg, "-y"] + inputs + ["-filter_complex", ";".join(filters), "-map", "[aout]",
                "-c:a", "libmp3lame", "-b:a", "192k", str(output_path)],
                check=True, capture_output=True, timeout=300,
            )
            logger.compose(f"✓ Padded sequential dialogue audio written to {output_path}")
            return output_path

        # Build complex audio mixing command
        inputs = []
        filter_parts = []
        audio_labels = []
        input_idx = 0

        for i, path in enumerate(valid_voices):
            inputs.extend(["-i", str(path)])
            filter_parts.append(f"[{input_idx}:a]volume={voice_volume}[v{i}]")
            audio_labels.append(f"[v{i}]")
            input_idx += 1

        if music_path and Path(music_path).exists():
            inputs.extend(["-i", str(music_path)])
            filter_parts.append(f"[{input_idx}:a]volume={music_volume},aloop=loop=-1:size=2e+09[music]")
            audio_labels.append("[music]")
            input_idx += 1

        if sfx_paths:
            for i, sfx in enumerate(sfx_paths):
                if Path(sfx).exists():
                    inputs.extend(["-i", str(sfx)])
                    filter_parts.append(f"[{input_idx}:a]volume=0.8[sfx{i}]")
                    audio_labels.append(f"[sfx{i}]")
                    input_idx += 1

        # Mix all audio tracks
        mix_input = "".join(audio_labels)
        filter_parts.append(f"{mix_input}amix=inputs={len(audio_labels)}:duration=longest[aout]")

        filter_str = ";".join(filter_parts)

        cmd = [self.ffmpeg, "-y"] + inputs + [
            "-filter_complex", filter_str,
            "-map", "[aout]",
            "-c:a", "libmp3lame",
            "-b:a", "192k",
            str(output_path),
        ]

        subprocess.run(cmd, check=True, capture_output=True, timeout=300)
        logger.compose(f"✓ Audio mixed to {output_path}")
        return output_path

    def create_final_film(
        self,
        video_path: Path,
        audio_path: Path,
        output_path: Path = None,
        add_credits: bool = False,
        title: str = None,
    ) -> Path:
        """
        Create the final film by combining video and audio.

        Args:
            video_path: Path to the merged video.
            audio_path: Path to the mixed audio.
            output_path: Output file path.
            add_credits: Whether to add title/credits overlay.
            title: Film title for the opening.

        Returns:
            Path to the final film.
        """
        output_path = output_path or self.final_dir / "final_film.mp4"
        output_path = Path(output_path)

        logger.compose("Creating final film...")

        if audio_path and Path(audio_path).exists():
            cmd = [
                self.ffmpeg, "-y",
                "-i", str(video_path),
                "-i", str(audio_path),
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-map", "0:v:0",
                "-map", "1:a:0",
                # The visual xfade timeline is 23 seconds (five 5s scenes minus
                # four 0.5s overlaps); clip padded scene audio to that timeline.
                "-shortest",
            ]

            if add_credits and title:
                cmd.extend([
                    "-vf", f"drawtext=text='{title}':fontcolor=white:fontsize=48:"
                           f"fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
                           f"x=(w-text_w)/2:y=(h-text_h)/2:enable='between(t,1,4)'",
                ])

            cmd.append(str(output_path))
        else:
            # Video only
            cmd = [
                self.ffmpeg, "-y",
                "-i", str(video_path),
                "-c", "copy",
                str(output_path),
            ]

        subprocess.run(cmd, check=True, capture_output=True, timeout=600)
        logger.compose(f"✓ Final film created: {output_path}")

        # Get final file info
        size = output_path.stat().st_size / (1024 * 1024)
        duration = self.get_video_duration(output_path)
        logger.compose(f"  Size: {size:.1f} MB | Duration: {duration:.1f}s")

        return output_path

    def lip_sync(self, video_path: Path, audio_path: Path, output_path: Path = None) -> Path:
        """Attempt CPU Wav2Lip and safely return the untouched video on failure.

        Wav2Lip requires its inference script and pretrained checkpoint; neither
        is bundled with the PyPI package.  A deployment can provide them with
        ``WAV2LIP_COMMAND`` (a command template containing {video}, {audio},
        and {output}), or set ``WAV2LIP_DIR`` and ``WAV2LIP_CHECKPOINT``.
        This intentionally never substitutes an unverified render.
        """
        import os
        import shlex

        video_path, audio_path = Path(video_path), Path(audio_path)
        if not video_path.is_file() or not audio_path.is_file():
            logger.warn("Lip sync skipped: scene video or audio is missing")
            return video_path
        output_path = Path(output_path or video_path.with_name(video_path.stem + "_lipsynced.mp4"))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        command_template = os.getenv("WAV2LIP_COMMAND", "").strip()
        try:
            if command_template:
                command = shlex.split(command_template.format(video=str(video_path), audio=str(audio_path), output=str(output_path)))
            else:
                wav2lip_dir = Path(os.getenv("WAV2LIP_DIR", "Wav2Lip"))
                checkpoint = Path(os.getenv("WAV2LIP_CHECKPOINT", str(wav2lip_dir / "checkpoints" / "wav2lip_gan.pth")))
                inference = wav2lip_dir / "inference.py"
                if not inference.is_file() or not checkpoint.is_file():
                    raise FileNotFoundError("Wav2Lip inference.py/checkpoint unavailable (PyPI wav2lip alone is insufficient)")
                command = ["python3", str(inference), "--checkpoint_path", str(checkpoint), "--face", str(video_path), "--audio", str(audio_path), "--outfile", str(output_path), "--nosmooth"]
            logger.compose("Attempting CPU Wav2Lip post-processing (this can be slow)...")
            result = subprocess.run(command, capture_output=True, text=True, timeout=3600)
            if result.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
                raise RuntimeError((result.stderr or result.stdout or "Wav2Lip produced no output")[-1000:])
            logger.compose(f"✓ Lip-synced scene: {output_path}")
            return output_path
        except Exception as exc:
            logger.warn(f"Lip sync unavailable/failed; retaining Runway video: {exc}")
            return video_path

    def upscale_video(
        self,
        input_path: Path,
        output_path: Path = None,
        target_width: int = None,
        target_height: int = None,
    ) -> Path:
        """
        Upscale a video to higher resolution.

        Args:
            input_path: Input video file.
            output_path: Output file path.
            target_width: Target width (default from config).
            target_height: Target height (default from config).

        Returns:
            Path to the upscaled video.
        """
        output_path = output_path or self.final_dir / "upscaled_film.mp4"
        target_width = target_width or self.output_width
        target_height = target_height or self.output_height

        logger.compose(f"Upscaling video to {target_width}x{target_height}...")

        cmd = [
            self.ffmpeg, "-y",
            "-i", str(input_path),
            "-vf", f"scale={target_width}:{target_height}:flags=lanczos",
            "-c:v", "libx264",
            "-preset", "slow",
            "-crf", "16",
            "-c:a", "copy",
            "-pix_fmt", "yuv420p",
            str(output_path),
        ]

        subprocess.run(cmd, check=True, capture_output=True, timeout=600)
        logger.compose(f"✓ Video upscaled to {output_path}")
        return output_path