---
name: produce
description: Autonomous rough-cut video engine for approved client footage.
version: 1.1.0
author: Eligoo AI Labs
license: MIT
metadata:
  tags: [video, content-production, client-isolated]
---

# Autonomous Rough Cut Engine

## Usage
```
Run via /brand-edit -> produce, with the path of the raw video
```

## What it does
Takes a raw face cam recording (any length, with retakes) and outputs a clean rough cut in original resolution. Removes:
- Retakes (keeps only the last take of each section)
- False starts and fragments
- Side conversations (talking to the AI about the script, not recording)
- Internal repetitions (e.g., double CTA starts)

Adds:
- 30ms audio fades at cut points (no clicks/pops)
- Room tone bed at 12% volume (fills micro-gaps naturally)
- Smart gap handling (preserves natural breaths between sentences)

## Requirements
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code)
- Python 3.10+
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- ffmpeg
- Speech-to-text keys in the client's `_system/.env` (set up by `/brand-connect`): `OPENAI_API_KEY` for English (without it the slower local model is used) and `SARVAM_API_KEY` for Tamil, Tanglish and other Indian languages

## How to run

1. **Get the video path** from the user argument
2. **Verify file exists**: check with `ls`
3. **Run the pipeline** from the bundled engine:
```bash
# from <SKILL_DIR>/engine  (SKILL_DIR = the folder holding the root SKILL.md of this bundle)
uv run python doctor.py "<client_workspace>"   # must print READY; shows which speech-to-text engine this client routes to
uv run python roughcut.py "<video_path>" --lang auto --out-dir "<client_workspace>/_system/produce" \
    --client-id <id> --brand-slug <slug> --workspace "<client_workspace>"
# --lang: auto (default: the client's declared speech language) or en / ta / hi ...; keys come from the client's _system/.env, never from chat
```
4. The script will:
   - Extract audio and analyze waveform (0.3s threshold)
   - Transcribe each speech chunk individually via OpenAI Whisper API
   - Find the last complete run-through
   - Detect and remove retakes (rapidfuzz + key word overlap + partial containment)
   - Build the rough cut with audio fades and room tone
   - Cross-verify by re-transcribing the output
   - Write a manifest JSON next to the output (hash, counts, warnings, approval_status). Never auto-open files.
5. **Report results** to the user: duration, chunks kept/skipped, any issues detected

## Output
- File saved to: `<out-dir>/<video_name>_<timestamp>/<video_name>_roughcut.mp4` (default out-dir: `./exports/produce`) plus `<video_name>_roughcut.manifest.json`
- Original resolution (1920x1080 or whatever the source is)
- CRF 16, AAC 256kbps (near-lossless quality)
- Ready to import into Descript, Premiere, or any editor for final assembly

## Architecture
- **Waveform-first**: 10ms RMS energy windows find exact speech boundaries
- **Per-chunk transcription**: Each speech chunk sent to OpenAI Whisper API separately (prevents merging retakes)
- **Last-take rule**: You record multiple takes, keep repeating until satisfied, then move on. Last take before a topic change = keeper.
- **Three-layer retake detection**:
  1. Text similarity (rapidfuzz token_sort_ratio > 60)
  2. Key word overlap coefficient > 0.60
  3. Partial containment (short chunk's first words appear in a later chunk)
- **Smart gap handling**: Natural breaths between kept chunks preserved, gaps where content was removed get room tone fill

## Settings
These defaults are tuned for a natural conversational speaking style. Adjust in `engine/roughcut.py` if your cadence differs:
- Silence merge threshold: 0.3s
- Min chunk duration: 1.0s
- Fragment max duration for partial containment: 3.0s
- Breath gap max: 1.5s
- Room tone volume: 12%


## Eligoo Integration Contract

- Receive `client_id`, `brand_slug`, workspace, approved script/transcript, output path, and artifact registry from Brand Kit.
- Consume approved Brand DNA, Brand Visual, Brand Strategy, Content Strategy, or Meta Ads Strategy where relevant; never use the package author's identity, products, links, or social accounts as client defaults.
- Inputs may be collected during onboarding, monthly planning, campaign start, or production cycle. Reuse approved inputs until changed or expired.
- Record source artifact, version, evidence status, asset rights, confidence, approval status, and rollback/supersession reference.
- Keep client files and generated outputs isolated by `client_id` and `brand_slug`.
- Do not publish, upload, send, or clear an asset for publication without explicit approval.
- If a connector, transcript, asset, font, or renderer is unavailable, return a truthful `pending_*` or `blocked_*` status; never claim completion.
- External tools must use allowlists, timeouts, cost limits, redacted logs, and idempotency keys.


## Notes (v2)
- The side-conversation and CTA heuristics in `engine/roughcut.py` (`side_keywords`, the word `comment`) are English. For other languages, review the `Keep/Skip` list printed in STEP 5 before trusting the cut.
