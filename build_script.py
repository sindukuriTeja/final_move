#!/usr/bin/env python3
"""
AI Film Studio - Interactive Script Builder

Guides you through creating a film script JSON file interactively.
Run: python build_script.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def prompt(text: str, default: str = None) -> str:
    """Prompt the user for input with an optional default."""
    if default:
        print(f"  {text} [{default}]: ", end="", flush=True)
        value = input().strip()
        return value if value else default
    else:
        print(f"  {text}: ", end="", flush=True)
        return input().strip()


def prompt_number(text: str, default: float = None, min_val: float = 0) -> float:
    """Prompt for a number."""
    if default:
        print(f"  {text} [{default}]: ", end="", flush=True)
        value = input().strip()
        if not value:
            return default
        try:
            num = float(value)
            return max(num, min_val)
        except ValueError:
            print(f"  Invalid number, using default: {default}")
            return default
    else:
        print(f"  {text} (min {min_val}): ", end="", flush=True)
        value = input().strip()
        try:
            num = float(value)
            return max(num, min_val)
        except ValueError:
            print(f"  Invalid number, using minimum: {min_val}")
            return min_val


def build_script():
    """Interactive script builder."""
    print("\n" + "=" * 60)
    print("  AI FILM STUDIO - Script Builder")
    print("=" * 60)
    print()

    # Film metadata
    print("📋 FILM METADATA")
    print("-" * 40)
    title = prompt("Film Title", "My AI Film")
    description = prompt("Film Description", "A cinematic short film created with AI")
    mood = prompt("Overall Mood", "dramatic and atmospheric")
    style = prompt("Visual Style", "cinematic, photorealistic, dramatic lighting")

    # Settings
    print("\n⚙️  FILM SETTINGS")
    print("-" * 40)
    num_scenes = int(prompt("Number of Scenes", "5"))
    duration_per_scene = prompt_number("Duration per Scene (seconds)", 5.0)

    # Build scenes
    scenes = []
    for i in range(1, num_scenes + 1):
        print(f"\n🎬 SCENE {i}/{num_scenes}")
        print("-" * 40)

        scene = {
            "number": i,
            "visual_prompt": prompt(
                f"Visual Description (what do we see?)",
                f"Scene {i} visual description",
            ),
            "motion_prompt": prompt(
                f"Motion/Camera Movement (how does it move?)",
                f"Slow cinematic camera movement, dramatic lighting",
            ),
            "duration": duration_per_scene,
            "mood": prompt(f"Scene Mood", mood),
            "camera_angle": prompt(
                f"Camera Angle",
                "wide establishing shot" if i == 1 else "medium shot",
            ),
            "negative_prompt": prompt(
                f"Negative Prompt (what to avoid?)",
                "cartoon, animation, low quality, blurry, deformed",
            ),
        }

        # Voice options
        voice_type = prompt(
            f"Voice Type (narration/dialogue/voiceover/none)",
            "narration" if i % 2 == 1 else "dialogue",
        )

        if voice_type == "narration":
            scene["narration"] = prompt("Narration Text")
        elif voice_type == "dialogue":
            speaker = prompt("Speaker Name", "Character")
            dialogue_text = prompt("Dialogue Text")
            scene["dialogue"] = [{"speaker": speaker, "text": dialogue_text}]
        elif voice_type == "voiceover":
            scene["voiceover"] = prompt("Voiceover Text")

        # Optional voice settings per scene
        use_custom_voice = prompt("Use custom voice settings? (y/n)", "n").lower() == "y"
        if use_custom_voice:
            scene["voice_id"] = prompt("Voice ID (ElevenLabs)", "")
            scene["voice_stability"] = prompt_number("Voice Stability (0.0-1.0)", 0.5)
            scene["voice_similarity"] = prompt_number("Voice Similarity (0.0-1.0)", 0.8)
            scene["voice_style"] = prompt_number("Voice Style (0.0-1.0)", 0.3)

        scenes.append(scene)

    # Build the script
    script = {
        "title": title,
        "description": description,
        "settings": {
            "aspect_ratio": "16:9",
            "resolution": "1920x1080",
            "fps": 24,
            "total_duration_target": num_scenes * duration_per_scene,
            "mood": mood,
            "style": style,
        },
        "scenes": scenes,
    }

    # Save
    output_filename = prompt(
        "Output filename",
        f"{title.replace(' ', '_').lower()}_script.json",
    )
    output_path = Path(__file__).parent / "templates" / output_filename

    with open(output_path, "w") as f:
        json.dump(script, f, indent=2)

    print(f"\n✅ Script saved to: {output_path}")
    print(f"   Total scenes: {num_scenes}")
    print(f"   Estimated duration: {num_scenes * duration_per_scene:.0f}s")
    print(f"\n   Run: python pipeline.py {output_path}")
    print()


def main():
    build_script()


if __name__ == "__main__":
    main()