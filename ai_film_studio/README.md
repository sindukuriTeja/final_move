# 🎬 AI Film Studio

A complete AI-powered film production pipeline that transforms your creative vision into cinematic videos.

## Pipeline Architecture

```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐     ┌─────────────┐
│   SCRIPT    │────▶│    NVIDIA    │────▶│    RUNWAY    │────▶│  ELEVENLABS │
│  (JSON)     │     │   IMAGES     │     │   VIDEOS     │     │    VOICE     │
└─────────────┘     └──────────────┘     └──────────────┘     └─────────────┘
       │                   │                    │                    │
       │                   ▼                    ▼                    ▼
       │            ┌──────────────┐     ┌──────────────┐     ┌─────────────┐
       └────────────│   SCENE 1    │────▶│   SCENE 1    │────▶│   AUDIO 1   │
                    │   IMAGE      │     │   VIDEO      │     │   TRACK     │
                    └──────────────┘     └──────────────┘     └─────────────┘
                            │                    │                    │
                            ▼                    ▼                    ▼
                    ┌──────────────┐     ┌──────────────┐     ┌─────────────┐
                    │   SCENE N    │────▶│   SCENE N    │────▶│   AUDIO N   │
                    │   IMAGE      │     │   VIDEO      │     │   TRACK     │
                    └──────────────┘     └──────────────┘     └─────────────┘
                                                             │
                                                             ▼
                                                     ┌──────────────┐
                                                     │   COMPOSER   │
                                                     │  (FFmpeg)    │
                                                     │              │
                                                     │ • Merge Vids │
                                                     │ • Mix Audio  │
                                                     │ • Transitions│
                                                     │ • Final Film │
                                                     └──────────────┘
```

## Quick Start

### 1. Install Dependencies

```bash
cd ai_film_studio
pip install -r requirements.txt
```

### 2. Set API Keys

Copy `.env.example` to `.env` and fill in your keys:

```bash
cp .env.example .env
# Edit .env with your API keys
```

### 3. Create Your Script

**Option A: Use the sample script**
```bash
python pipeline.py templates/sample_script.json
```

**Option B: Build interactively**
```bash
python build_script.py
```

**Option C: Write your own JSON script** (see `templates/sample_script.json` for format)

### 4. Run the Pipeline

```bash
# Full pipeline (images → videos → voice → compose → final film)
python pipeline.py templates/sample_script.json

# Run specific steps only
python pipeline.py templates/sample_script.json --steps videos,compose,finalize

# Dry run (preview without generating)
python pipeline.py templates/sample_script.json --dry-run

# Custom output directory
python pipeline.py templates/sample_script.json --output ./my_movie
```

## Script Format

Each scene in your script JSON needs:

| Field | Required | Description |
|-------|----------|-------------|
| `visual_prompt` | ✅ | What the scene looks like (for NVIDIA image generation) |
| `motion_prompt` | ✅ | Camera movement and action (for Runway video generation) |
| `duration` | ⚡ | Scene length in seconds (default: 5) |
| `narration` | 🔊 | Narrator text (for ElevenLabs voice) |
| `dialogue` | 🔊 | Character dialogue array |
| `voiceover` | 🔊 | Voiceover text |
| `mood` | 💡 | Scene atmosphere (enhances prompts) |
| `camera_angle` | 💡 | Camera perspective |
| `negative_prompt` | 💡 | What to avoid in the image |

At least one voice field (`narration`, `dialogue`, or `voiceover`) should be set per scene for audio.

## Services

| Service | API | Purpose |
|---------|-----|---------|
| **NVIDIA NIM** | `flux.1-dev` | High-quality cinematic image generation |
| **Runway** | `gen4.5` / `seedance2_5` | Image-to-video & text-to-video generation |
| **ElevenLabs** | `eleven_multilingual_v2` / `eleven_v3` | Professional voice generation |
| **FFmpeg** | Local | Video merging, audio mixing, final composition |

## Output

The pipeline produces:
- `output/images/` — Cinematic still images per scene
- `output/videos/` — Video clips per scene
- `output/audio/` — Voice audio tracks per scene
- `output/final/` — Merged video, mixed audio, and final film

## Configuration

Edit `config.env` to customize:
- Model selection (NVIDIA, Runway, ElevenLabs)
- Resolution and aspect ratio
- Voice settings (stability, similarity, style)
- Output quality settings

## Tips for Best Results

1. **Visual Prompts**: Be specific about lighting, composition, and mood
2. **Motion Prompts**: Describe camera movement clearly (dolly, pan, zoom, tracking)
3. **Voice**: Use ElevenLabs voice IDs that match your character
4. **Duration**: 5 seconds per scene is optimal for Runway
5. **Transitions**: The composer adds smooth crossfade transitions automatically