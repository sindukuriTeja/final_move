"""
Build "The Lift" as a full 2-minute episode.
8 scenes × 3 clips each × 5s = 120 seconds.
Each clip uses a varied motion prompt for visual diversity.
"""
import subprocess, os, json, time, requests, base64
from pathlib import Path
from PIL import Image
import numpy as np
from collections import deque

from core.config import Config
from core.logger import Logger
from services.elevenlabs_service import ElevenLabsService
from services.runway_service import RunwayService
from services.composer_service import FilmComposer, _find_ffmpeg

Config.validate()

OUT = Path("/opt/sandbox/workspace/ai_film_studio_clone/output/the_lift_2min")
OUT.mkdir(parents=True, exist_ok=True)
for d in ["backgrounds", "start_frames", "raw_clips", "scene_videos", "audio", "final"]:
    (OUT / d).mkdir(exist_ok=True)

FFMPEG = subprocess.check_output(
    ["python3", "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
    text=True
).strip()

logger = Logger("Lift2Min", log_file=str(OUT / "pipeline.log"))
runway = RunwayService()
elevenlabs = ElevenLabsService()

# ── Characters ──────────────────────────────────────────────
ROOT = Path("/opt/sandbox/workspace/ai_film_studio_clone")
CHARACTERS = {
    "Anto":    {"img": str(ROOT / "output/images/characters/single/G_Crab.png"),    "color": "green"},
    "Decklan": {"img": str(ROOT / "output/images/characters/single/Star_Crab.png"), "color": "yellow"},
    "Nessa":   {"img": str(ROOT / "output/images/characters/single/Purple_Blob.png"),"color": "purple"},
    "Deirdre": {"img": str(ROOT / "output/images/characters/single/Blue_Alien.png"), "color": "blue"},
    "Gerald":  {"img": str(ROOT / "output/images/characters/single/Red_Crab.png"),   "color": "red"},
}

VOICE_MAP = {
    "Anto": "IKne3meq5aSn9XLyUdCD",
    "Decklan": "TX3LPaxmHKxFdv7VOQHJ",
    "Nessa": "hpp4J3VqNfWAUOO0d1Us",
    "Deirdre": "cgSgspJ2msm6clMCkdW9",
    "Gerald": "SOYHLrjzK2X1ezoPC6cr",
}

STYLE = (
    "Handmade Aardman-style plasticine claymation figure with visible fingerprint "
    "texture, in a real live-action Dublin street scene, macro photography scale, "
    "shallow depth of field, natural Irish daylight. Orange-red claws."
)

# ── 8 Scenes × 3 clip variants ──────────────────────────────
SCENES = [
    {
        "num": 1, "beat": "COLD OPEN",
        "bg_prompt": "A broken estate lift entrance in a Dublin council estate courtyard, "
            "concrete walls, peeling paint, a hand-written OUT OF ORDER sign taped "
            "crooked over the lift doors flapping in the wind, ground-level macro shot, "
            "real photoreal Dublin, natural overcast Irish light, wide cinematic shot",
        "characters": ["Anto"],
        "positions": {"Anto": {"x": 500, "y": 480, "scale": 0.45}},
        "motion_prompts": [
            f"A hand-written OUT OF ORDER sign taped crooked over a broken lift door flaps in the wind. A small green claymation superhero figure with a pink mohawk and sunglasses stands alone beneath it, chest-out, staring up at the lift like it's a mountain. Stop-motion feel, locked-off camera. {STYLE}",
            f"Close-up on the green claymation figure's determined face as it stares upward at the broken lift. The OUT OF ORDER sign flaps above. Wind blows slightly. Stop-motion feel, slow push-in camera. {STYLE}",
            f"Wide shot of the green claymation figure standing alone beneath the flapping OUT OF ORDER sign in the Dublin estate courtyard. The figure looks small against the giant concrete walls. Stop-motion feel, slow zoom out. {STYLE}",
        ],
        "dialogue": [],
    },
    {
        "num": 2, "beat": "LAUNCH",
        "bg_prompt": "A broken estate lift motor housing visible through a gap in the panel, "
            "Dublin council estate courtyard, concrete and brick walls, ground-level "
            "macro photography, natural overcast Irish light, cinematic shot",
        "characters": ["Anto", "Decklan"],
        "positions": {
            "Anto": {"x": 350, "y": 440, "scale": 0.35},
            "Decklan": {"x": 650, "y": 450, "scale": 0.33},
        },
        "motion_promposes": [
            f"A small green claymation superhero figure points at a broken lift motor housing with dramatic leader energy. Beside him, a small yellow claymation figure with stalk eyes grins and holds up a card deck, flipping past slides nobody asked for. Stop-motion feel, locked-off camera. {STYLE}",
            f"Close-up on the green figure pointing dramatically at the motor housing, saying 'Phase two.' The yellow figure beside it flips through cards rapidly with a grin. Stop-motion feel, slight camera pan between them. {STYLE}",
            f"The yellow figure shows a card to the green figure who looks at it unimpressed. The yellow figure shrugs cheerfully. Stop-motion feel, animated on twos, poses snap and hold. {STYLE}",
        ],
        "dialogue": [
            {"speaker": "Anto", "text": "Right. Here's the plan. Phase two."},
            {"speaker": "Decklan", "text": "If I may — slide fourteen."},
        ],
    },
    {
        "num": 3, "beat": "ESCALATION 1",
        "bg_prompt": "Dublin council estate courtyard with broken lift, wide shot showing "
            "concrete ground, brick walls, overcast sky, ground-level macro photography, "
            "natural Irish daylight, cinematic composition",
        "characters": ["Anto", "Decklan", "Nessa"],
        "positions": {
            "Anto": {"x": 250, "y": 450, "scale": 0.30},
            "Decklan": {"x": 500, "y": 460, "scale": 0.28},
            "Nessa": {"x": 750, "y": 440, "scale": 0.32},
        },
        "motion_prompts": [
            f"A small purple claymation blob figure with a cape stands with arms folded, heavy-lidded and flat, looking at a broken lift motor. A green mohawk figure and yellow stalk-eyed figure stand beside it, looking at the motor. The purple figure uncrosses its arms — the first sign of engagement. Stop-motion feel, locked-off camera. {STYLE}",
            f"Close-up on the purple blob figure's heavy-lidded, flat expression. It looks at the motor, then at the other figures. It says nothing but uncrosses its arms. Stop-motion feel, slow push-in. {STYLE}",
            f"The three claymation figures stand together looking at the broken motor. The purple figure's arms are now uncrossed, ready to help. The green figure gestures at the motor. Stop-motion feel, wide shot. {STYLE}",
        ],
        "dialogue": [
            {"speaker": "Nessa", "text": "That's not my problem."},
        ],
    },
    {
        "num": 4, "beat": "ESCALATION 2",
        "bg_prompt": "Close-up of a broken lift motor housing on a Dublin council estate, "
            "rusty bolts and concrete bracket, ground-level macro photography, "
            "natural overcast Irish light, dramatic shadows",
        "characters": ["Anto", "Decklan", "Nessa", "Deirdre"],
        "positions": {
            "Anto": {"x": 200, "y": 430, "scale": 0.27},
            "Decklan": {"x": 430, "y": 440, "scale": 0.25},
            "Nessa": {"x": 660, "y": 420, "scale": 0.28},
            "Deirdre": {"x": 890, "y": 450, "scale": 0.25},
        },
        "motion_prompts": [
            f"Multiple small claymation figures heave together at a broken motor housing. One orange-red claw slips clean off a bolt. The motor drops an inch and lands on the same crooked bracket. Stop-motion feel, animated on twos, frame-to-frame boiling, locked-off camera. {STYLE}",
            f"The purple blob figure throws its head back in outrage — nothing actually breaks, nobody's hurt. A giant resident crosses the courtyard behind them without looking up. The outrage lands on precisely nothing. Stop-motion feel, wide shot. {STYLE}",
            f"Close-up on the motor housing as multiple claymation claws grip and heave. One claw slips off the bolt. The motor drops an inch with a thud. Stop-motion feel, tight framing. {STYLE}",
        ],
        "dialogue": [
            {"speaker": "Nessa", "text": "SNAP."},
        ],
    },
    {
        "num": 5, "beat": "TURN",
        "bg_prompt": "Dublin council estate courtyard, wide shot with a painted staircase in "
            "the background, overcast natural light, ground-level macro photography, "
            "real photoreal Dublin, cinematic composition",
        "characters": ["Deirdre", "Anto"],
        "positions": {
            "Deirdre": {"x": 400, "y": 420, "scale": 0.38},
            "Anto": {"x": 800, "y": 460, "scale": 0.30},
        },
        "motion_prompts": [
            f"A small blue claymation superhero figure with a red suit and yellow G emblem drifts into frame unhurried at roughly 60% speed, total serenity on its face. It speaks a profound quote about doors and stairs, then turns and walks off to find paint for a sign. Stop-motion feel, locked-off camera. {STYLE}",
            f"The blue figure walks off frame at 60% speed, utterly calm. The green mohawk figure watches it go, confused, then follows anyway. The yellow and purple figures also follow. Stop-motion feel, wide shot. {STYLE}",
            f"Close-up on the blue figure's serene face as it delivers its philosophical quote. Total calm, unhurried delivery. Stop-motion feel, slow push-in. {STYLE}",
        ],
        "dialogue": [
            {"speaker": "Deirdre", "text": "The door that will not open was never a door. We don't need a lift. We need better stairs."},
        ],
    },
    {
        "num": 6, "beat": "EMOTIONAL FLOOR",
        "bg_prompt": "Dublin council estate courtyard ground level, concrete surface with "
            "scattered clay particles, shallow depth of field, natural overcast "
            "Irish light, cinematic macro photography",
        "characters": ["Decklan"],
        "positions": {"Decklan": {"x": 500, "y": 430, "scale": 0.45}},
        "motion_prompts": [
            f"A small yellow claymation figure with stalk eyes looks down at a card deck in its claws. Its usual bright forward lean stalls for one beat — quiet, deflated. Then it picks itself up and moves on. Stop-motion feel, no motion blur, animated on twos, locked-off camera, emotional stillness. {STYLE}",
            f"Close-up on the yellow figure's card deck lying uselessly on the concrete ground. The figure's stalk eyes droop. One beat of quiet sadness. Stop-motion feel, tight framing. {STYLE}",
            f"The yellow figure picks up its deck, straightens up, and moves forward with renewed determination. Stop-motion feel, slow tracking shot. {STYLE}",
        ],
        "dialogue": [
            {"speaker": "Decklan", "text": "Slide fourteen was good though."},
        ],
    },
    {
        "num": 7, "beat": "BUTTON",
        "bg_prompt": "Dublin council estate courtyard with a freshly painted EXPRESS STAIRS "
            "sign on the wall, a giant smartphone visible in the background filming, "
            "natural overcast Irish light, ground-level macro photography, cinematic composition",
        "characters": ["Gerald"],
        "positions": {"Gerald": {"x": 450, "y": 420, "scale": 0.42}},
        "motion_prompts": [
            f"A small red claymation figure with spiky black hair arrives beside a freshly painted EXPRESS STAIRS sign, cape draped like a dressing gown, utterly unhurried. It turns into a giant phone camera with wounded grandeur and claims credit for something it did not do. Stop-motion feel, locked-off camera. {STYLE}",
            f"Close-up on the red figure's face as it turns to the giant phone camera with wounded grandeur. It says 'Mine, from the start. Link in bio.' Stop-motion feel, tight framing. {STYLE}",
            f"The red figure stands beside the EXPRESS STAIRS sign, posing for the giant phone camera. Cape draped dramatically. Stop-motion feel, slow zoom out. {STYLE}",
        ],
        "dialogue": [
            {"speaker": "Gerald", "text": "Mine, from the start. Link in bio."},
        ],
    },
    {
        "num": 8, "beat": "TAG",
        "bg_prompt": "Close-up of the broken lift door in Dublin council estate, the hand-written "
            "OUT OF ORDER sign still taped crooked and flapping, a small orange-red "
            "claw-shaped scuff mark visible low on the door, ground-level macro "
            "photography, natural overcast Irish light, cinematic final shot",
        "characters": [],
        "positions": {},
        "motion_prompts": [
            f"A broken lift door with a hand-written OUT OF ORDER sign still flapping in the wind. Low on the door, one small orange-red claw-shaped scuff mark is visible — nobody cleaned it off, nobody will. The sign continues to flap. Stop-motion feel, locked-off camera, final tag shot. {STYLE}",
            f"Close-up on the orange-red claw-shaped scuff mark on the broken lift door. The OUT OF ORDER sign flaps above. The camera holds on the scuff mark. Stop-motion feel, tight framing. {STYLE}",
            f"Wide shot of the broken lift door with the OUT OF ORDER sign still flapping. The claw scuff mark is visible low on the door. The wind blows. Nothing has changed. Stop-motion feel, slow zoom out, final shot. {STYLE}",
        ],
        "dialogue": [],
    },
]

# ── Helper: flood-fill grey bg removal ──────────────────────
def remove_gray_bg(img):
    img_rgba = img.convert("RGBA")
    data = np.array(img_rgba)
    h, w = data.shape[:2]
    corners = [data[0, 0, :3], data[0, -1, :3], data[-1, 0, :3], data[-1, -1, :3]]
    bg_color = np.mean(corners, axis=0)
    mask = np.zeros((h, w), dtype=bool)
    queue = deque()
    for x in range(w):
        queue.append((0, x)); queue.append((h - 1, x))
    for y in range(1, h - 1):
        queue.append((y, 0)); queue.append((y, w - 1))
    while queue:
        y, x = queue.popleft()
        if mask[y, x]: continue
        pixel = data[y, x, :3]
        if np.sqrt(np.sum((pixel - bg_color) ** 2)) < 40:
            mask[y, x] = True
            if y > 0: queue.append((y - 1, x))
            if y < h - 1: queue.append((y + 1, x))
            if x > 0: queue.append((y, x - 1))
            if x < w - 1: queue.append((y, x + 1))
    data[mask, 3] = 0
    return Image.fromarray(data, "RGBA")

# ── Helper: create start frame ──────────────────────────────
def create_start_frame(bg_path, characters_in_scene, positions, variant=0):
    bg = Image.open(bg_path).resize((1280, 720)).convert("RGBA")
    frame = bg.copy()
    for cname in characters_in_scene:
        c = CHARACTERS[cname]
        raw = Image.open(c["img"])
        char_img = remove_gray_bg(raw)
        bbox = char_img.getbbox()
        if bbox:
            pad = 5
            char_img = char_img.crop((
                max(0, bbox[0] - pad), max(0, bbox[1] - pad),
                min(char_img.width, bbox[2] + pad), min(char_img.height, bbox[3] + pad)
            ))
        pos = positions[cname]
        # Slight position offset per variant for visual diversity
        x_off = variant * 30
        scale = pos["scale"] * (0.95 + variant * 0.05)
        new_w = max(1, int(char_img.width * scale))
        new_h = max(1, int(char_img.height * scale))
        img_resized = char_img.resize((new_w, new_h), Image.LANCZOS)
        frame.paste(img_resized, (pos["x"] + x_off, pos["y"]), img_resized)
    return frame

# ── Helper: generate background ─────────────────────────────
def gen_background(prompt, scene_num):
    path = OUT / "backgrounds" / f"scene_{scene_num:03d}.png"
    if path.exists() and path.stat().st_size > 1000:
        return path
    headers = {
        "Authorization": f"Bearer {Config.NVIDIA_API_KEY}",
        "Content-Type": "application/json",
    }
    url = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-dev"
    payload = {"prompt": prompt, "width": 1280, "height": 720, "seed": 200 + scene_num}
    logger.info(f"Scene {scene_num}: generating background...")
    resp = requests.post(url, headers=headers, json=payload, timeout=120)
    if resp.status_code == 200:
        data = resp.json()
        b64 = None
        arts = data.get("artifacts")
        if arts and isinstance(arts, list) and arts:
            b64 = arts[0].get("base64")
        if not b64:
            b64 = data.get("b64_json")
        if b64:
            path.write_bytes(base64.b64decode(b64))
            logger.info(f"  ✓ Background saved")
            return path
    logger.error(f"  ✗ Background failed")
    return None

# ── Helper: generate Runway clip ────────────────────────────
def gen_clip(prompt, start_frame_path, scene_num, clip_num):
    path = OUT / "raw_clips" / f"scene_{scene_num:03d}_clip_{clip_num:03d}.mp4"
    if path.exists() and path.stat().st_size > 1000:
        return path
    logger.info(f"  Scene {scene_num} Clip {clip_num}: generating...")
    try:
        vp = runway.generate_video(
            prompt=prompt, image_path=str(start_frame_path),
            output_path=path, duration=5, retry=2, poll_interval=15,
        )
        if vp and vp.exists():
            logger.info(f"    ✓ Saved")
            return vp
    except Exception as e:
        logger.error(f"    ✗ {e}")
    return None

# ── Helper: generate voice audio ────────────────────────────
def gen_voice(text, speaker, scene_num, line_num):
    path = OUT / "audio" / f"scene_{scene_num:03d}_line_{line_num:03d}_{speaker}.mp3"
    if path.exists() and path.stat().st_size > 100:
        return path
    voice_id = VOICE_MAP.get(speaker)
    if not voice_id:
        logger.error(f"No voice for {speaker}")
        return None
    try:
        elevenlabs.generate_speech(text=text, output_path=path, voice_id=voice_id)
        logger.info(f"  ✓ {speaker}: \"{text[:40]}...\"")
        return path
    except Exception as e:
        logger.error(f"  ✗ {speaker}: {e}")
        return None

# ═══════════════════════════════════════════════════════════
# MAIN PIPELINE
# ═══════════════════════════════════════════════════════════

print("=" * 60)
print("  LITTLE SUPER CLAWS — THE LIFT (2-MINUTE EDITION)")
print("  8 scenes × 3 clips × 5s = 120 seconds")
print("=" * 60)

# ── STEP 1: Generate backgrounds ────────────────────────────
print("\n📸 STEP 1: Generating 8 backgrounds...")
bg_paths = []
for scene in SCENES:
    bg = gen_background(scene["bg_prompt"], scene["num"])
    bg_paths.append(bg)
    print(f"  Scene {scene['num']}: {'OK' if bg else 'FAIL'}")

# ── STEP 2: Generate 24 Runway clips ────────────────────────
print("\n🎬 STEP 2: Generating 24 Runway clips (3 per scene)...")
clip_paths = {}  # {scene_num: [clip1, clip2, clip3]}
for scene in SCENES:
    sn = scene["num"]
    clip_paths[sn] = []
    for vi in range(3):
        sf_path = OUT / "start_frames" / f"scene_{sn:03d}_v{vi}.png"
        sf = create_start_frame(bg_paths[sn - 1], scene["characters"], scene["positions"], variant=vi)
        sf.convert("RGB").save(sf_path, "PNG")

        clip = gen_clip(scene["motion_prompts"][vi], sf_path, sn, vi + 1)
        clip_paths[sn].append(clip)
        print(f"  Scene {sn} Clip {vi+1}: {'OK' if clip else 'FAIL'}")

# ── STEP 3: Merge 3 clips per scene into 15s scene videos ──
print("\n🔗 STEP 3: Merging clips into 15s scene videos...")
for scene in SCENES:
    sn = scene["num"]
    clips = [c for c in clip_paths[sn] if c and c.exists()]
    if not clips:
        print(f"  Scene {sn}: NO CLIPS, skipping")
        continue
    dst = OUT / "scene_videos" / f"scene_{sn:03d}.mp4"
    # Concat clips, normalize to 15s
    list_file = OUT / f"scene_{sn:03d}_list.txt"
    with open(list_file, "w") as f:
        for c in clips:
            f.write(f"file '{c.resolve()}'\n")
    ok = subprocess.run([
        FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-t", "15", str(dst)
    ], capture_output=True, text=True, timeout=120).returncode == 0
    print(f"  Scene {sn}: {'OK' if ok else 'FAIL'} ({len(clips)} clips)")
    list_file.unlink(missing_ok=True)

# ── STEP 4: Generate voice audio ────────────────────────────
print("\n🎤 STEP 4: Generating voice audio...")
audio_files = []  # (scene_num, audio_path)
for scene in SCENES:
    sn = scene["num"]
    dialogue = scene.get("dialogue", [])
    if not dialogue:
        continue
    clips = []
    for li, line in enumerate(dialogue):
        af = gen_voice(line["text"], line["speaker"], sn, li)
        if af:
            clips.append(af)
    if clips:
        # Concat dialogue clips
        concat_list = OUT / f"dialogue_{sn:03d}_list.txt"
        with open(concat_list, "w") as f:
            for c in clips:
                f.write(f"file '{c.resolve()}'\n")
        out_audio = OUT / "audio" / f"scene_{sn:03d}_dialogue.wav"
        subprocess.run([
            FFMPEG, "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_list), "-ar", "44100", "-ac", "2",
            str(out_audio)
        ], capture_output=True, timeout=30)
        concat_list.unlink(missing_ok=True)
        audio_files.append((sn, out_audio))
        print(f"  Scene {sn}: audio OK")

# ── STEP 5: Build full 120s audio track ─────────────────────
print("\n🔊 STEP 5: Building full 120s audio track...")
pcm_dir = OUT / "pcm"
pcm_dir.mkdir(exist_ok=True)

for sn in range(1, 9):
    pcm = OUT / "pcm" / f"scene_{sn:03d}.pcm"
    # Find dialogue audio for this scene
    dia = next((a for s, a in audio_files if s == sn), None)
    if dia and dia.exists():
        # Extract dialogue, pad to 15s
        subprocess.run([
            FFMPEG, "-y", "-i", str(dia),
            "-af", "apad=pad_dur=15,atrim=0:15",
            "-f", "s16le", "-ar", "44100", "-ac", "2", str(pcm)
        ], capture_output=True, timeout=30)
    else:
        # Silent 15s
        subprocess.run([
            FFMPEG, "-y", "-f", "lavfi",
            "-i", "anullsrc=r=44100:cl=stereo:d=15",
            "-f", "s16le", str(pcm)
        ], capture_output=True, timeout=30)

# Concat all PCM
full_pcm = OUT / "pcm" / "full.pcm"
import glob
with open(full_pcm, "wb") as out:
    for p in sorted(pcm_dir.glob("scene_*.pcm")):
        out.write(p.read_bytes())

# Convert to m4a
full_audio = OUT / "audio_full.m4a"
subprocess.run([
    FFMPEG, "-y", "-f", "s16le", "-ar", "44100", "-ac", "2",
    "-i", str(full_pcm), "-c:a", "aac", "-b:a", "192k", str(full_audio)
], capture_output=True, timeout=60)
print("  Full audio built")

# ── STEP 6: Merge all 8 scene videos with xfade ─────────────
print("\n🎞️ STEP 6: Merging 8 scene videos with crossfade transitions...")

# Build xfade chain for 8 scenes of 15s each with 1s crossfade
# Total = 8*15 - 7*1 = 113s
scene_videos = []
for sn in range(1, 9):
    sv = OUT / "scene_videos" / f"scene_{sn:03d}.mp4"
    if sv.exists():
        scene_videos.append(sv)

if len(scene_videos) < 2:
    print("  ERROR: Not enough scene videos!")
else:
    inputs = [f"-i {sv}" for sv in scene_videos]
    # Build xfade filter
    xfades = []
    prev = "v0"
    offset = 15 - 1  # 14s
    for i in range(1, len(scene_videos)):
        xfades.append(f"[{prev}][{i}:v]xfade=transition=fade:duration=1.0:offset={offset:.1f}[xf{i}]")
        prev = f"xf{i}"
        offset += 14  # Each subsequent transition is 14s later

    out_video = OUT / "video_merged.mp4"
    cmd = [FFMPEG, "-y"] + [str(v) for v in scene_videos] + [
        "-filter_complex", "; ".join(xfades),
        "-map", f"[{prev}]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        str(out_video)
    ]
    ok = subprocess.run(cmd, capture_output=True, text=True, timeout=600).returncode == 0
    print(f"  Video merged: {'OK' if ok else 'FAIL'}")

    # Trim audio to match video
    video_dur = float(subprocess.run(
        [FFMPEG, "-i", str(out_video)], capture_output=True, text=True, timeout=10
    ).stderr.split("Duration: ")[1].split(",")[0].split(":") if "Duration:" in subprocess.run(
        [FFMPEG, "-i", str(out_video)], capture_output=True, text=True, timeout=10
    ).stderr else "113")