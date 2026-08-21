"""Merge 5 enhanced scene videos with crossfade transitions into final cinematic film."""
import argparse
import subprocess
from pathlib import Path

# FIX: Use relative paths instead of hardcoded sandbox paths
BASE = Path(__file__).resolve().parent / "ai_film_studio" / "output" / "final"
ENHANCED = BASE / "enhanced_scenes"
OUTPUT = BASE / "cinematic_final.mp4"

SCENES = [
    ENHANCED / "scene_001_enhanced.mp4",
    ENHANCED / "scene_002_enhanced.mp4",
    ENHANCED / "scene_003_enhanced.mp4",
    ENHANCED / "scene_004_enhanced.mp4",
    ENHANCED / "scene_005_enhanced.mp4",
]

CROSSFADE = 0.8  # 0.8 second crossfade


def _find_ffmpeg():
    """Find ffmpeg binary."""
    import shutil
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if Path(exe).exists():
            return exe
    except Exception:
        pass
    return "ffmpeg"


def merge_with_xfade():
    """Merge 5 videos using xfade chain."""
    ffmpeg = _find_ffmpeg()
    print(f"Merging {len(SCENES)} scenes with {CROSSFADE}s crossfade transitions...")

    inputs = []
    for s in SCENES:
        inputs.extend(["-i", str(s)])

    vf = []
    af = []

    # xfade offset is relative to the start of the ACCUMULATED output
    # Scene 0+1: offset = 5 - 0.8 = 4.2 (fade starts at 4.2s into the 5s+5s output)
    # Scene 01+2: offset = 4.2 + 5 - 0.8 = 8.4
    # Scene 012+3: offset = 8.4 + 5 - 0.8 = 12.6
    # Scene 0123+4: offset = 12.6 + 5 - 0.8 = 16.8

    step = 5.0 - CROSSFADE  # 4.2

    # First pair
    vf.append(f"[0:v][1:v]xfade=transition=fade:duration={CROSSFADE}:offset={step:.1f}[v01]")
    af.append(f"[0:a][1:a]acrossfade=d={CROSSFADE}:c1=tri:c2=tri[a01]")

    # Remaining pairs
    for i in range(2, len(SCENES)):
        prev_v = f"v{''.join(str(j) for j in range(i))}"
        cur_v = f"v{''.join(str(j) for j in range(i + 1))}"
        offset = (i) * step
        vf.append(f"[{prev_v}][{i}:v]xfade=transition=fade:duration={CROSSFADE}:offset={offset:.1f}[{cur_v}]")

        prev_a = f"a{''.join(str(j) for j in range(i))}"
        cur_a = f"a{''.join(str(j) for j in range(i + 1))}"
        af.append(f"[{prev_a}][{i}:a]acrossfade=d={CROSSFADE}:c1=tri:c2=tri[{cur_a}]")

    final_v = f"v{''.join(str(j) for j in range(len(SCENES)))}"
    final_a = f"a{''.join(str(j) for j in range(len(SCENES)))}"

    filter_complex = ";".join(vf + af)

    cmd = (
        [ffmpeg, "-y"]
        + inputs
        + [
            "-filter_complex", filter_complex,
            "-map", f"[{final_v}]",
            "-map", f"[{final_a}]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            str(OUTPUT),
        ]
    )

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

    if result.returncode == 0:
        size = OUTPUT.stat().st_size / 1024 / 1024
        print(f"✓ Cinematic film created: {OUTPUT}")
        print(f"  Size: {size:.1f} MB")
        return True
    else:
        print(f"✗ Merge failed: {result.stderr[-500:]}")
        return False


def merge_simple_concat():
    """Fallback: simple concat."""
    ffmpeg = _find_ffmpeg()
    print("Using simple concat fallback...")
    concat_list = BASE / "concat_list.txt"
    with open(concat_list, "w") as f:
        for s in SCENES:
            f.write(f"file '{s.resolve()}'\n")

    cmd = [
        ffmpeg, "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(OUTPUT),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    concat_list.unlink(missing_ok=True)

    if result.returncode == 0:
        size = OUTPUT.stat().st_size / 1024 / 1024
        print(f"✓ Film created (concat): {OUTPUT} | {size:.1f} MB")
        return True
    else:
        print(f"✗ Concat failed: {result.stderr[-500:]}")
        return False


if __name__ == "__main__":
    if not merge_with_xfade():
        merge_simple_concat()