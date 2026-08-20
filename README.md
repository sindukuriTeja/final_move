# 🎬 AI Film Studio

A complete AI-powered film production pipeline that generates cinematic short films with:

- **AI-generated backgrounds** via NVIDIA FLUX
- **Real animated motion** via Runway Gen-4.5 image-to-video
- **Character-consistent dialogue** via ElevenLabs voices
- **Cinematic post-production** with crossfade transitions, letterboxing, and subtitle overlays

## 🎥 Sample Film

**"Dublin Run"** — 5 colorful cartoon characters running through iconic Dublin locations with synchronized dialogue.

### Characters
| Character | Color | Voice |
|-----------|-------|-------|
| G-Crab | Green | Leader |
| Red Crab | Red | Energetic |
| Purple Blob | Purple | Deep |
| Blue Alien | Blue | Smooth |
| Star Crab | Yellow | Bright |

## 📁 Project Structure

```
ai_film_studio/
├── core/
│   ├── config.py          # Configuration & API key management
│   └── logger.py          # Colored logging system
├── services/
│   ├── nvidia_service.py     # NVIDIA FLUX image generation
│   ├── runway_service.py     # Runway Gen-4.5 video generation
│   ├── elevenlabs_service.py # ElevenLabs voice synthesis
│   └── composer_service.py   # FFmpeg video/audio composition
├── pipeline.py                  # Original pipeline (basic)
├── consistent_pipeline.py       # Character-consistent pipeline
├── real_video_pipeline.py       # Runway Gen-4.5 real motion pipeline
├── cinematic_pipeline.py        # Cinematic enhancement pipeline
├── merge_cinematic.py           # Final merge with crossfades
├── build_script.py              # Build automation
├── templates/                   # Script templates
│   ├── sample_script.json
│   └── dublin_run_script.json
├── output/
│   ├── images/characters/       # Character assets
│   └── final/                   # Generated film output
├── config.env                   # Default configuration
├── .env                         # API keys (gitignored)
└── requirements.txt             # Python dependencies
```

## 🚀 Setup

### 1. Clone & Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API Keys

Copy `.env.example` to `.env` and fill in your keys:

```bash
NVIDIA_API_KEY=your_nvidia_api_key
RUNWAY_API_KEY=your_runway_api_key
ELEVENLABS_API_KEY=your_elevenlabs_api_key
```

### 3. Run the Pipeline

```bash
# Cinematic pipeline (recommended - full quality)
python3 cinematic_pipeline.py

# Real video pipeline (Runway Gen-4.5 motion)
python3 real_video_pipeline.py

# Character-consistent pipeline (original)
python3 consistent_pipeline.py
```

## 🎯 Pipeline Steps

1. **Background Generation** — NVIDIA FLUX creates Dublin street scenes
2. **Start Frame Composition** — Characters composited onto backgrounds
3. **Video Generation** — Runway Gen-4.5 animates each scene with real motion
4. **Voice Synthesis** — ElevenLabs generates consistent character dialogue
5. **Cinematic Enhancement** — Letterboxing, overlays, subtitles, fade transitions
6. **Final Merge** — All scenes merged with crossfade transitions

## ⚙️ Configuration

Edit `config.env` to customize:

| Setting | Default | Description |
|---------|---------|-------------|
| `NVIDIA_IMAGE_MODEL` | `flux.1-dev` | Image generation model |
| `RUNWAY_VIDEO_MODEL` | `gen4.5` | Video generation model |
| `VIDEO_RATIO` | `1280:720` | Output aspect ratio |
| `DEFAULT_SCENE_DURATION` | `5` | Scene duration in seconds |
| `OUTPUT_FPS` | `24` | Output frame rate |

## 📋 Requirements

- Python 3.10+
- FFmpeg (bundled via `imageio-ffmpeg`)
- NVIDIA API key (for FLUX image generation)
- Runway API key (for Gen-4.5 video generation)
- ElevenLabs API key (for voice synthesis)

## 📄 License

MIT