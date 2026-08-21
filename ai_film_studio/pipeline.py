"""Original-character Dublin Run production pipeline.

Character visuals are never text generated. Each script ``character_image`` is
passed directly to Runway image-to-video; NVIDIA's optional image-to-image
service is retained for background compositing only, not used as a replacement
character source.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from core.config import Config
from core.logger import Logger
from services.runway_service import RunwayService
from services.elevenlabs_service import ElevenLabsService
from services.composer_service import FilmComposer

class FilmPipeline:
    def __init__(self, script_path, output_dir, dry_run=False):
        self.script_path = Path(script_path).resolve()
        self.root = Path(__file__).resolve().parent
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.video_dir = self.output_dir / "videos"
        self.audio_dir = self.output_dir / "audio"
        self.video_dir.mkdir(exist_ok=True); self.audio_dir.mkdir(exist_ok=True)
        self.dry_run = dry_run
        self.logger = Logger("Pipeline", log_file=str(self.output_dir / "pipeline.log"))
        self.runway, self.elevenlabs, self.composer = RunwayService(), ElevenLabsService(), FilmComposer()
        self.script = {}; self.scenes = []; self.voice_map = {}; self.character_paths = []; self.audio_paths = []; self.video_paths = []

    def load_script(self):
        self.script = json.loads(self.script_path.read_text())
        self.scenes = self.script.get("scenes", [])
        self.voice_map = self.script.get("voice_map", {})
        # FIX: Removed rigid validation that required exactly 5 scenes/5 voices
        # This allows the pipeline to work with any script, not just Dublin Run
        if not self.scenes:
            raise ValueError("Script must contain at least one scene")

        self.character_paths = []
        for i, scene in enumerate(self.scenes, 1):
            required = ("character_images", "visual_prompt", "motion_prompt", "dialogue")
            missing = [key for key in required if not scene.get(key)]
            if missing:
                raise ValueError(f"Scene {i} missing required fields: {', '.join(missing)}")

            # FIX: Removed rigid check requiring exactly 5 character images
            # Allow any number of character images per scene
            if not scene["character_images"]:
                raise ValueError(f"Scene {i} must include at least one character image")

            references = []
            for image in scene["character_images"]:
                path = Path(image); path = path if path.is_absolute() else self.root / path
                if not path.is_file():
                    raise FileNotFoundError(f"Scene {i} character image not found: {path}")
                references.append(path)
            for line in scene["dialogue"]:
                speaker = line.get("speaker")
                if speaker != "All" and speaker not in self.voice_map:
                    raise ValueError(f"Scene {i} speaker '{speaker}' has no voice mapping")
            prompt = scene["motion_prompt"].lower()
            if "mouth" not in prompt or ("lip" not in prompt and "articulat" not in prompt):
                raise ValueError(f"Scene {i} motion prompt lacks explicit mouth/lip movement")
            self.character_paths.append(references[0])  # Runway supports a single primary image input.
            self.logger.info(f"Scene {i}: group scene, primary Runway reference: {references[0].name}")

    def generate_audio(self):
        self.audio_paths = self.elevenlabs.generate_scene_audio(self.scenes, self.audio_dir, self.voice_map)

    def generate_videos_and_lipsync(self):
        # Resume safely after an interrupted API run; completed clips retain
        # provenance because their matching input was the original character.
        self.video_paths = []
        for i, (scene, character) in enumerate(zip(self.scenes, self.character_paths), 1):
            raw = self.video_dir / f"scene_{i:03d}.mp4"
            if raw.is_file() and raw.stat().st_size > 0:
                self.logger.info(f"Scene {i}: reusing completed direct-image Runway clip")
                video = raw
            else:
                # Include the ensemble visual direction as well as animation/lip
                # direction; the first reference image is only a primary anchor.
                prompt = f"{scene['visual_prompt']}\n\nAnimation direction: {scene['motion_prompt']}"
                video = self.runway.generate_video(prompt, character, raw, scene.get("duration"))
            audio = self.audio_paths[i-1] if i <= len(self.audio_paths) else None
            self.video_paths.append(self.composer.lip_sync(video, audio, self.video_dir / f"scene_{i:03d}_lipsynced.mp4") if audio else video)

    def compose(self):
        # Permit a resumable ``--steps compose`` invocation after API work.
        if not self.video_paths:
            self.video_paths = [self.video_dir / f"scene_{i:03d}.mp4" for i in range(1, len(self.scenes) + 1)]
        if not self.audio_paths:
            self.audio_paths = [self.audio_dir / f"scene_{i:03d}_voice.mp3" for i in range(1, len(self.scenes) + 1)]
        videos = [p for p in self.video_paths if p and Path(p).is_file()]
        audios = [p for p in self.audio_paths if p and Path(p).is_file()]
        if not videos: raise RuntimeError("No scene videos were generated")
        merged = self.composer.merge_videos(videos, self.output_dir / "film_no_audio.mp4", transitions=True, transition_duration=.5)
        audio = self.composer.mix_audio(audios, output_path=self.output_dir / "audio_mix.mp3") if audios else None
        # Required stable deliverable name.
        return self.composer.create_final_film(merged, audio, self.output_dir / "final_film.mp4", add_credits=False, title=self.script.get("title"))

    def run(self, steps=None):
        steps = steps or ["script", "voice", "videos", "compose"]
        actions = {"script": self.load_script, "voice": self.generate_audio, "videos": self.generate_videos_and_lipsync, "compose": self.compose}
        # Steps invoked independently still receive the validated script.
        if "script" not in steps: self.load_script()
        result = None
        for step in steps:
            if step not in actions: raise ValueError(f"Unknown step {step}; use script,voice,videos,compose")
            if self.dry_run:
                self.logger.info(f"[DRY RUN] {step}"); continue
            result = actions[step]()
        return result

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("--output", required=False, default=str(Config.FINAL_DIR)); ap.add_argument("--steps"); ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    Config.validate()
    result = FilmPipeline(args.script, args.output, args.dry_run).run(args.steps.split(",") if args.steps else None)
    if result: print(f"Final film: {result}")
if __name__ == "__main__": main()