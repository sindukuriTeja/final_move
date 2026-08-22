"""
Assemble "The Lift" 2-minute video from pre-existing scene clips.
- 8 scenes x 15s = 120s video (already extended)
- Generate voice audio for scenes with dialogue
- Build full 120s audio track
- Merge videos with crossfade transitions
- Mux final video + audio
"""
import subprocess, os, glob
from pathlib import Path

ROOT = Path("/opt/sandbox/workspace/ai_film_studio_clone")
OUT = ROOT / "output/the_lift_2min"
OUT.mkdir(parents=True, exist_ok=True)
for d in ["audio", "pcm", "final"]:
    (OUT / d).mkdir(exist_ok=True)

FFMPEG = subprocess.check_output(
    ["python3", "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
    text=True
).strip()

# ── Voice map ───────────────────────────────────────────────
VOICE_MAP = {
    "Anto": "IKne3meq5aSn9XLyUdCD",
    "Decklan": "TX3LPaxmHKxFdv7VOQHJ",
    "Nessa": "hpp4J3VqNfWAUOO0d1Us",
    "Deirdre": "cgSgspJ2msm6clMCkdW9",
    "Gerald": "SOYHLrjzK2X1ezoPC6cr",
}

# ── Dialogue per scene ──────────────────────────────────────
DIALOGUE = {
    2: [
        {"speaker": "Anto", "text": "Right. Here's the plan. Phase two."},
        {"speaker": "Decklan", "text": "If I may — slide fourteen."},
    ],
    3: [
        {"speaker": "Nessa", "text": "That's not my problem."},
    ],
    4: [
        {"speaker": "Nessa", "text": "SNAP."},
    ],
    5: [
        {"speaker": "Deirdre", "text": "The door that will not open was never a door. We don't need a lift. We need better stairs."},
    ],
    6: [
        {"speaker": "Decklan", "text": "Slide fourteen was good though."},
    ],
    7: [
        {"speaker": "Gerald", "text": "Mine, from the start. Link in bio."},
    ],
}

print("=" * 60)
print("  THE LIFT 2-MINUTE ASSEMBLY")
print("=" * 60)

# ═══════════════════════════════════════════════════════════
# STEP 1: Generate voice audio for each scene with dialogue
# ═══════════════════════════════════════════════════════════
print("\n🎤 STEP 1: Generating voice audio...")

from services.elevenlabs_service import ElevenLabsService
elevenlabs = ElevenLabsService()

audio_files = {}  # {scene_num: wav_path}

for sn, lines in DIALOGUE.items():
    print(f"\n  Scene {sn}:")
    clips = []
    for li, line in enumerate(lines):
        speaker = line["speaker"]
        text = line["text"]
        voice_id = VOICE_MAP[speaker]
        out_mp3 = OUT / "audio" / f"scene_{sn:03d}_line_{li:03d}_{speaker}.mp3"

        if out_mp3.exists() and out_mp3.stat().st_size > 100:
            print(f"    ✓ {speaker} (cached): \"{text[:50]}\"")
        else:
            try:
                elevenlabs.generate_speech(text=text, output_path=out_mp3, voice_id=voice_id)
                print(f"    ✓ {speaker}: \"{text[:50]}\"")
            except Exception as e:
                print(f"    ✗ {speaker}: {e}")
                continue

        # Convert mp3 to wav for easier concatenation
        out_wav = OUT / "audio" / f"scene_{sn:03d}_line_{li:03d}_{speaker}.wav"
        subprocess.run([
            FFMPEG, "-y", "-i", str(out_mp3),
            "-ar", "44100", "-ac", "2", str(out_wav)
        ], capture_output=True, timeout=10)
        clips.append(out_wav)

    if clips:
        # Concat all dialogue lines for this scene
        out_scene_wav = OUT / "audio" / f"scene_{sn:03d}_dialogue.wav"
        list_file = OUT / "audio" / f"scene_{sn:03d}_concat.txt"
        with open(list_file, "w") as f:
            for c in clips:
                f.write(f"file '{c.resolve()}'\n")
        subprocess.run([
            FFMPEG, "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file), "-ar", "44100", "-ac", "2",
            str(out_scene_wav)
        ], capture_output=True, timeout=30)
        list_file.unlink(missing_ok=True)
        audio_files[sn] = out_scene_wav
        print(f"    → Scene {sn} dialogue: OK")

print("\n  Audio generation complete!")

# ═══════════════════════════════════════════════════════════
# STEP 2: Build full 120s audio track (8 scenes × 15s)
# ═══════════════════════════════════════════════════════════
print("\n🔊 STEP 2: Building 120s audio track...")

pcm_dir = OUT / "pcm"
pcm_dir.mkdir(exist_ok=True)

for sn in range(1, 9):
    pcm = pcm_dir / f"scene_{sn:03d}.pcm"
    dia = audio_files.get(sn)

    if dia and dia.exists():
        # Extract dialogue, pad to 15s with silence
        subprocess.run([
            FFMPEG, "-y", "-i", str(dia),
            "-af", "apad=pad_dur=15,atrim=0:15",
            "-f", "s16le", "-ar", "44100", "-ac", "2", str(pcm)
        ], capture_output=True, timeout=30)
        print(f"  Scene {sn}: dialogue → 15s PCM")
    else:
        # Silent 15s
        subprocess.run([
            FFMPEG, "-y", "-f", "lavfi",
            "-i", "anullsrc=r=44100:cl=stereo:d=15",
            "-f", "s16le", str(pcm)
        ], capture_output=True, timeout=30)
        print(f"  Scene {sn}: silence → 15s PCM")

# Concat all PCM files
full_pcm = pcm_dir / "full.pcm"
with open(full_pcm, "wb") as out:
    for p in sorted(pcm_dir.glob("scene_*.pcm")):
        out.write(p.read_bytes())

print(f"  Full PCM written: {full_pcm.stat().st_size / 1024:.0f} KB")

# Convert to AAC
full_audio = OUT / "audio_full.m4a"
subprocess.run([
    FFMPEG, "-y", "-f", "s16le", "-ar", "44100", "-ac", "2",
    "-i", str(full_pcm), "-c:a", "aac", "-b:a", "192k", str(full_audio)
], capture_output=True, timeout=60)
print(f"  Full audio: {full_audio.stat().st_size / 1024:.0f} KB")

# ═══════════════════════════════════════════════════════════
# STEP 3: Merge 8 scene videos with crossfade transitions
# ═══════════════════════════════════════════════════════════
print("\n🎞️  STEP 3: Merging 8 scene videos with crossfades...")

scene_videos = []
for sn in range(1, 9):
    sv = OUT / "scene_videos" / f"scene_{sn:03d}.mp4"
    if sv.exists():
        scene_videos.append(sv)

print(f"  Found {len(scene_videos)} scene videos")

if len(scene_videos) >= 2:
    # Build xfade chain: 8 scenes of 15s with 1s crossfade
    # Total = 8*15 - 7*1 = 113s
    inputs = []
    for sv in scene_videos:
        inputs.append(str(sv))

    # Build xfade filter chain
    xfades = []
    prev = "v0"
    offset = 14.0  # 15s - 1s fade
    for i in range(1, len(scene_videos)):
        xfades.append(f"[{prev}][{i}:v]xfade=transition=fade:duration=1.0:offset={offset:.1f}[xf{i}]")
        prev = f"xf{i}"
        offset += 14.0  # Each transition 14s after the previous

    out_video = OUT / "video_merged.mp4"
    cmd = [FFMPEG, "-y"] + inputs + [
        "-filter_complex", "; ".join(xfades),
        "-map", f"[{prev}]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        str(out_video)
    ]

    print("  Running xfade merge...")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if result.returncode == 0:
        print(f"  ✓ Video merged: {out_video.stat().st_size / 1024 / 1024:.1f} MB")
    else:
        print(f"  ✗ Merge failed: {result.stderr[-500:]}")

    # Get video duration
    probe = subprocess.run(
        [FFMPEG, "-i", str(out_video)], capture_output=True, text=True, timeout=10
    )
    dur_str = probe.stderr
    if "Duration:" in dur_str:
        dur = dur_str.split("Duration: ")[1].split(",")[0]
        print(f"  Video duration: {dur}")

# ═══════════════════════════════════════════════════════════
# STEP 4: Mux final video + audio
# ═══════════════════════════════════════════════════════════
print("\n🎬 STEP 4: Muxing final video + audio...")

final_out = OUT / "final" / "the_lift_2min_final.mp4"
video_in = OUT / "video_merged.mp4"

if video_in.exists() and full_audio.exists():
    cmd = [
        FFMPEG, "-y",
        "-i", str(video_in),
        "-i", str(full_audio),
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(final_out)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode == 0:
        size = final_out.stat().st_size / 1024 / 1024
        print(f"  ✓ FINAL VIDEO: {final_out} ({size:.1f} MB)")
    else:
        print(f"  ✗ Mux failed: {result.stderr[-500:]}")
else:
    print(f"  ✗ Missing inputs: video={video_in.exists()}, audio={full_audio.exists()}")

print("\n" + "=" * 60)
print("  ASSEMBLY COMPLETE!")
print("=" * 60)