---
title: HK Speed Sentinel
emoji: 🚨
colorFrom: red
colorTo: blue
sdk: docker
app_port: 7860
---

# HK Speed Sentinel 🚨🇭🇰

A mobile-first PWA + Python backend that tracks **Hong Kong temporary police speed cameras** ("Safe driving speed locations" / 「安全車速位置」 announced on RTHK Radio) alongside all **official Transport Department fixed speed enforcement cameras**, complete with a **2-stage tactical co-driver voice alert system** (English & Cantonese).

## Key Features
- **Live RTHK Radio 1 & Radio 3 HLS Capture**: Pure-Python MPEG-TS → ADTS AAC demuxer connects directly to RTHK's live streams (no `ffmpeg` required) and uses **Gemini API** to transcribe traffic bulletins and extract temporary speed camera locations.
- **Zero-Radio Instant Overview**: Open the app to immediately see all active temporary speed cameras on a dark-mode Hong Kong radar map + list, or tap **🎙️ Speak All Locations** to hear them read aloud in English or Cantonese.
- **Live GPS Drive Mode & Tactical Voice Alerts**:
  - Synthesized Web Audio radar chimes (distinct from normal phone alerts).
  - **Stage 1 (Early Warning ~950m)**: Dual-tone radar chime + road, direction, landmark, and speed limit callout.
  - **Stage 2 (Urgent Warning ~380m)**: Triple-pulse tactical alert + immediate speed check warning + flashing HUD countdown bar.
- **Official HK Transport Department Fixed Cameras**: Automatically syncs ~160+ real fixed speed camera housings from `td.gov.hk` (`locations_of_sec.kmz`).
- **Built-in HK Expressway Drive Simulator**: Test Tolo Highway, Island Eastern Corridor, and West Kowloon Highway routes right from your desk.

## Quick Start
```bash
chmod +x run.sh
./run.sh
```
Then open **http://localhost:8000** in your browser (or open `http://<your-mac-local-ip>:8000` on your phone and tap **Add to Home Screen**).

To enable live RTHK audio AI transcription, add your `GEMINI_API_KEY` either in `.env` (copy `.env.example`) or inside the **➕ Report & Setup** tab in the UI.
