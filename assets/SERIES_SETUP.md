# LITTLE SUPER CLAWS — Series Setup

## Folder Structure

```
ai_film_studio_clone/
├── assets/                          ← YOUR REUSABLE ASSETS (keep these!)
│   ├── characters/
│   │   ├── raw/
│   │   │   └── lineup_master.png    ← Original 4500×900 lineup
│   │   ├── extracted/               ← Clean character images
│   │   │   ├── 01_Blue_Alien.png    ← Deirdre
│   │   │   ├── 02_Red_Crab.png      ← Gerald
│   │   │   ├── 03_Purple_Blob.png   ← Nessa
│   │   │   ├── 04_Star_Crab.png     ← Decklan
│   │   │   └── 05_G_Crab.png        ← Anto
│   │   └── CHARACTERS.md            ← Full character reference card
│   └── SERIES_SETUP.md              ← This file
│
├── output/
│   └── the_lift_2min/               ← Episode 1 output
│       ├── scene_videos/            ← 8 scenes × 15s each
│       ├── audio/                   ← Voice clips
│       └── final/
│           └── the_lift_2min_final.mp4  ← Final 2-min episode
│
├── the_lift_pipeline.py             ← Episode 1 pipeline
└── assemble_lift_2min.py            ← Assembly script
```

## Characters (5 Heroes)

| # | Visual Name | Script Name | Color | Voice ID | Personality |
|---|-------------|-------------|-------|----------|-------------|
| 1 | Blue Alien | **Deirdre** | 🔵 | `cgSgspJ2msm6clMCkdW9` | Calm, wise, philosophical |
| 2 | Red Crab | **Gerald** | 🔴 | `SOYHLrjzK2X1ezoPC6cr` | Late-arriving, vain, influencer |
| 3 | Purple Blob | **Nessa** | 🟣 | `hpp4J3VqNfWAUOO0d1Us` | Sassy, reluctant, secretly loyal |
| 4 | Star Crab | **Decklan** | 🟡 | `TX3LPaxmHKxFdv7VOQHJ` | Nervous, carries presentation cards |
| 5 | G-Crab | **Anto** | 🟢 | `IKne3meq5aSn9XLyUdCD` | Leader, determined, pink mohawk |

## Visual Style Prompt (use in every Runway/NVIDIA prompt)

```
Handmade Aardman-style plasticine claymation figure with visible fingerprint
texture, in a real live-action Dublin street scene, macro photography scale,
shallow depth of field, natural Irish daylight. Orange-red claws.
```

## How to Make a New Episode

1. Write a script with scene beats and dialogue (like `superclaws-sample-episode-the-lift.md`)
2. Create a pipeline script (copy `the_lift_pipeline.py` as a template)
3. Point `CHARACTERS` dict to `assets/characters/extracted/`
4. Run the pipeline → generates scenes with Runway Gen-4.5
5. Assemble with crossfade transitions and synced audio

## API Services Used

| Service | Purpose | Config |
|---------|---------|--------|
| NVIDIA FLUX | Background image generation | `NVIDIA_API_KEY` in `.env` |
| Runway Gen-4.5 | Image-to-video animation | `RUNWAY_API_KEY` in `.env` |
| ElevenLabs | Voice/dialogue generation | `ELEVENLABS_API_KEY` in `.env` |
| FFmpeg | Video/audio assembly | Built-in |

## Episode 1 — "The Lift"

- **Script:** `superclaws-sample-episode-the-lift.md`
- **Pipeline:** `the_lift_pipeline.py`
- **Output:** `output/the_lift_2min/final/the_lift_2min_final.mp4` (37 MB, 1:53)
- **Scenes:** 8 beats × 15s = 120s with crossfade transitions