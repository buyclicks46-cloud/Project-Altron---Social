# How to read each kind of source

*Side file of `fastlane`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: Phase 1, step 1 (The source).*

| Source | How to read it |
|---|---|
| Instagram reel link | `python <skills>/content-strategy/scripts/pull_reel_transcripts.py W --reel-urls {link} --purpose fastlane` (about USD 0.015; falls back to `APIFY_TOKEN_2`). **Both accounts at their daily limit** (it prints "stopped at the account's daily allowance"): download with `yt-dlp -o "W/02-content-plan/_research/fastlane/{src}/source.%(ext)s" --write-info-json {link}` and transcribe locally, as for an uploaded video. |
| Other video link (YouTube, Shorts, TikTok, X) | `yt-dlp` as above (no login, no cookies), then transcribe. |
| Uploaded video | Transcribe: Whisper `medium` from `~/.claude-video-skills-data/soundeffects-venv` for English; `/content-strategy`'s Sarvam `transcribe_reels.py` for Tamil or mixed Tamil (Whisper garbles Tamil). Then look at 8 frames across it (`ffmpeg -i source.mp4 -vf "fps=8/{seconds},scale=480:-1,tile=4x2" sheet.jpg`) for on-screen text. |
| Instagram carousel or image post link | Try `yt-dlp --write-info-json` (caption, owner, likes) and the image download. Images not saved (Instagram often refuses image posts without a login): ask the owner to save the slides as images and upload them. Never log in. |
| Story | Stories expire and need a login: the owner uploads a screenshot or a screen recording. Read it as images or a video. |
| Images or screenshots (any number) | Open each one and read every word on it, in order. |
| Article link | WebFetch the page; take the title and body text only. |
| PDF, doc or pasted text | Read the text. |
