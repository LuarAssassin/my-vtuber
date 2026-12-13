# Azure Magus — Zero-SDK WebGL2 Live2D Studio

A self-contained **Zero-SDK WebGL2 Live2D VTuber Studio** paired with a **Blender 3D Midnight Mansion Stage**, featuring a 56-layer pixel-aligned TYPE-MOON inspired heroine with dual Western sailor outfits, local MediaPipe ARKit 52 face tracking, audio-driven AIUEO lip-sync, and 60 FPS transparent Alpha WebM recording for content creation & OBS.

![Full Studio & Dual Outfits](assets/qa/qa_seg_full_studio.png)

## Highlights

- **56 Surgical RGBA Layers + Cubism/PS-Compatible Layered PSD** ([scripts/extract_layers.py](scripts/extract_layers.py), [assets/psd/my_vtuber_sailor.psd](assets/psd/my_vtuber_sailor.psd))
  - Chroma-pure front hair & seamless bangs (zero baked eyebrows, zero collar wedges)
  - Symmetric Live2D eye anatomy: 60-point Catmull-Rom sclera, notch-free obsidian iris, separate upper/lower lashes, calm neutral blink, happy smile blink, 4x-supersampled starlight sparkles, and centered dizzy swirls
  - Dual Western sailor outfits (`ivory` / `navy`) with per-outfit brooches, neckerchiefs, skirts, and inpainted torsos
- **Zero-SDK WebGL2 Live2D Engine** ([studio/src/engine/renderer.ts](studio/src/engine/renderer.ts), [studio/src/engine/physics.ts](studio/src/engine/physics.ts))
  - Premultiplied-alpha WebGL2 pipeline with RGB edge-bled textures (zero bilinear dark/white fringes)
  - 4×4 Cubic Bézier Surface FFD deformation & two-pass WebGL2 Hardware Stencil eye clipping
  - True upper-eyelid-drop Bezier blinking with arch flattening and zero double-lash ghosting
  - Body → Neck → Head forward kinematics with neck counter-tracking & 2.5D cylindrical foreshortening
  - Multi-segment coupled spring-pendulum physics (ahoge, bangs, cheek side locks, back hair, twin ribbons, neckerchief, skirt, iris bounce)
  - Unified model-space ambient light harmony (`v_modelUv`) + true WebGL Multiply pass for Magus Gloom
- **Creator & Streaming Toolkit** ([studio/src/main.ts](studio/src/main.ts))
  - Local MediaPipe Face Landmarker (ARKit 52 blendshapes + One-Euro smoothing + privacy point-cloud mode)
  - Real-time microphone & imported voiceover (`.wav`/`.mp3`) AIUEO lip-sync with one-click play-and-record
  - 60 FPS VP9 transparent Alpha WebM recording (16:9 / 9:16 / 1:1)
  - Headless Blender 5.3 GPU-rendered 3D study background, foreground desk overlay, and looping starlight video ([blender/build_studio.py](blender/build_studio.py))

## Visual QA Verification

| Eyes & Blinking (1.0 → 0.55 → 0.18 → 0.0 / Smile / Gaze) | 2.5D Head Turn, Neck & Hair Physics |
| :---: | :---: |
| ![Eyes & Blinking](assets/qa/qa_seg_eyes_blink.png) | ![Head & Hair](assets/qa/qa_seg_head_hair.png) |

| Mouth AIUEO & Anime FX |
| :---: |
| ![Mouth & FX](assets/qa/qa_seg_mouth_fx.png) |

## Quick Start

```bash
cd studio
npm install
npm run dev
```

### OBS Transparent Browser Source

Add a Browser Source in OBS pointing to:

```text
http://127.0.0.1:5173/?obs=1&bg=transparent
```

Supported query parameters:
- `obs=1` — frameless OBS mode with hidden UI controls
- `outfit=ivory|navy` — switch between Spring/Autumn Ivory and Winter Navy sailor uniforms
- `bg=studio3d_loop|studio3d_still|transparent|dark|green`
- `desk=1|0` — toggle 3D foreground desk overlay

### Shortcuts
- `1`–`8`: Expression presets (Neutral, Gentle Smile, Airhead, Starlight Sparkle, Blush, Sweat, Dizzy, Magus Serious)
- `O`: Toggle outfit (`ivory` ⇄ `navy`)
- `H`: Show / hide studio control panel

## Rebuilding Assets & Running Visual QA

```bash
# Re-extract 56 RGBA layers + rig_manifest.json + layered PSD
python scripts/extract_layers.py

# Re-render Blender 3D midnight study (requires Blender + GPU)
blender --background --python blender/build_studio.py
blender --background blender/studio_mansion.blend --python blender/render_studio_layers.py

# Run Playwright multi-segment visual QA capture suite
python scripts/qa_closeup_suite.py 5173
```
