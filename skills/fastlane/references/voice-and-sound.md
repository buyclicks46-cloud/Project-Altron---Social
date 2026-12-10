# Voice and sound for a fast-lane reel or voiced story (tested live on a reel, fl-01, 2026-11-17; a story uses the same steps against its own length, not yet run live)

Voice and sound are mandatory (owner). Order: pace check -> render -> edit graphics -> voiceover -> mux into the edit -> sound effects -> `_final.mp4` -> approval.

**talking-head-render (AI presenter) goes voice first:** pace check -> voiceover, finished and checked -> presenter clip made from that file (`render-provider` `references/providers.md`, HeyGen) -> edit graphics -> sound effects -> `_final.mp4` -> approval. The lips follow the voice file, so re-recording a line later means a new paid clip.

## Stock voice (Sarvam text-to-speech), the route used when the owner has no cloned voice
- `POST https://api.sarvam.ai/text-to-speech`, header `api-subscription-key` (key `SARVAM_API_KEY` from the workspace `_system/.env`, never printed). Body: `text`, `language_code` (`en-IN`, `ta-IN`, `hi-IN`), `speaker` (lowercase), `model` (`bulbul:v3`), `pace` (0.5-2.0 on v3), `speech_sample_rate`, `output_audio_codec`. Response: `audios[0]` base64 WAV. Max 2500 characters a request (v3).
- Price (sarvam.ai/api-pricing, 2026-11-17): Bulbul v3 INR 30 per 10,000 characters pay-as-you-go (v4-flash INR 20). A 28 s reel is about 450 characters, so about INR 1.4 a run.
- The voice list has no tone descriptions. Method that worked: the same short line (the one with the key word, e.g. "tap Approve") in 4 speakers, transcribe each locally, drop any that mishears the key word (priya and simran did, aditya and amit did not), pick one provisionally, and the owner listens. Never claim a voice is warm or natural from the machine check; the owner's ear decides.
- Say numbers as words ("seven thousand five hundred rupees") and spell acronyms apart ("D M DEMO"); captions keep the written form.
- Pace: one clip per scene, measure each, set `pace` so the total fits (fl-01: 1.2 gave 166 words a minute, 27.2 s). Place each line at `max(scene start - 0.2, previous end + 0.22)`; the voice may flow into the next scene. Build the track with ffmpeg `adelay` + `amix normalize=0`, `loudnorm=I=-16:TP=-1.5`, padded to the reel length.
- Time the on-screen labels to the spoken lines, and the end card to the spoken ask. Card and label text must match the QA'd line word for word.
- **Check the finished audio, not just the clips:** transcribe the final mix locally. On fl-01 pace 1.2 slurred the key word ("tap Approve" heard as "tap a proof") and "D M DEMO" was heard as "D-Maw"; the fix was pace 1.0 for the key line and "D M, demo" for the acronym. Keep the key-word line at natural pace and speed up the others; give the quiet scenes' slack to the dense ones (lines may start up to 0.4 s before their scene).
- **Levels that passed `qa_mix.py` (peak limit -1.0 dBFS):** voice track -2 dB after `loudnorm` (peak -3.5), SFX track built with `--duck-margin-db 9`, then lowered 6 dB and mixed by `amix normalize=0`; mix peak -2.7. Whooshes in the gaps between spoken lines are what reach full scale, so lowering the margin alone does not help. If `qa_mix.py` flags two moments closer than 500 ms, drop the weaker one from `events.json` (a list; each item has a `moment` key) instead of fighting it.

## Brand voice on ElevenLabs (an existing voice, e.g. Eligoo's Liam; tested live on fl-04, 2026-11-23)
- The voice is the one `/brand-audio` saved in `_system/providers.json` `voice` (`provider`, `voice_id`, `model`). Run `/voiceover-render`: `python -I scripts/voiceover.py run --engine elevenlabs --voice-id <voice_id> --script <lines.json> --out 03-creatives/reel/{post_id}/voiceover`. Numbers as words in `say` ("zero point zero one percent"), the written form in `orig`.
- **Takes and cost:** about 3 takes per line, up to 6 when the check finds a mismatch, and each take is checked by ElevenLabs' transcription. So characters used = about 3 x the script's characters (fl-04: 330 characters, 5 lines -> 15 voice calls + 15 checks). On the free plan this spends the month's character allowance, not money; check what is left first with a free read, `GET https://api.elevenlabs.io/v1/user/subscription` (`character_count` / `character_limit`).
- **Money cap:** the run needs `caps.max_jobs.tts` and `caps.max_jobs.stt` in `_system/routine.json` (calls per day; fl-04 needed 15 each). Without them the run stops before any call (see the Gate).
- **Word timings** (one caption or card per word): the run writes line timings (`timing.json`), not words. Get the words free on this PC: `python transcribe.py <voiceover.wav> --out <dir>/words.json --lang en --model small` from `/brand-sound-effect`'s `engine/`, or local Whisper with `word_timestamps=True`. Never give Whisper an `initial_prompt` with the script: on fl-04 it skipped the first 6 seconds.
- Listen for the brand name: on fl-04 the check heard "Eligoo" as "Elegoo" (score 0.987, not flagged). Only the owner's ear decides.

- **Free-plan allowance (found on fl-05, 2026-11-24):** read `character_count` / `character_limit` BEFORE a run and again before any test call. Every call spends characters, including a tiny test. fl-05's two recordings used 10,000 of 10,000 and the third run stopped on HTTP 401 with an empty body: that 401 means "allowance used up", not a bad key. A run that stops part-way leaves its finished lines in the version folder but writes no `runs.json`, so `--only ... --base vN` fails: write `{}` to `vN/runs.json` by hand to reuse those lines.
- **Per-day caps trip fast on a re-record:** fl-05 hit `tts` 70/70 and `stt` 70/70 in one day (3 recordings and a pace test). Only the owner raises a cap; show the call count and what is still needed, then ask.

## Fallback: Sarvam stock voice, sped up and cut tight (fl-05 v6, 2026-11-24)
When ElevenLabs is used up and the owner picks Sarvam (`bulbul:v3`, speaker `varun`, `en-IN`):
- Record at `pace` 1.2 (the API's own pace), then speed up afterwards with free `ffmpeg -af atempo=1.2` (keeps pitch) instead of paying for a faster take. Join the lines with `voice_lib.join(wavs, out, gap=0.12)`: ox8erlin speaks with almost no pauses. 132 words came to 35 s (224 wpm).
- `atempo` changes line lengths, so take **word timings after** the speed-up and the join. Timings from OpenAI `whisper-1` (the owner's pick, about USD 0.004 for 35 s, one `stt` call through the gateway) or free local `faster-whisper small`; both read the finished `voiceover.wav`.
- Same text and same pace = the gateway returns the saved result (no new call), so re-using lines 2-10 and re-recording only a changed hook line costs one `tts` call.
- Template: `fl-05/_build/fl05_varun.py` in the Eligoo workspace.

## Speed and length of a built-in-code reel
ox8erlin's 20 reels: 224-305 words a minute (median about 270), 26-37 s (median about 32 s). Those figures describe that creator's picture style only: speed and word count follow `conductor/references/script-rules.md` (about 215 words a minute, owner 2026-11-27; Tamil or Tanglish about 170, owner 2026-12-05). See brand-edit pro-edit "Option 2 default look".

## Cloned voice
`/voice-profile-build` (recording and consent) then `/voiceover-render`. Not mapped in the production map yet.

## Sound effects
Mux the voice into the edited cut first (the sound step reads the video's own audio as the voice reference), then `/brand-sound-effect` on `reel_{post_id}_{date}_edit.mp4` with `--mux-out ..._final.mp4`. Run its scripts without `-I` (they import sibling modules). Mark moments with `--add "ms|role|label"` (add `|left` or `|right` when the thing is on that side); roles: hit, build, cut, accent, shutter, ui. Give the end card its own sound after the last word, so the reel never ends on dead silence. A code-built reel (ox8erlin default) takes about 3-7 a minute-tenth: derive the moments from the plan (swipe -> cut, burn -> accent, punch -> hit, every 2nd hard cut -> shutter, sticker -> ui, plus the hook) and pass `--max-per-min 40`. See `brand-sound-effect` "Code-built reels".

## Pauses follow the speaker, not the commas *(owner, 2026-12-01)*
The retime step (e.g. `fl-11/_build/fl11_retime.py`) adds 0.21 s at a comma. Add it only at a comma that ends a piece of 6 or more words; a comma inside a short list is not a breath. fl-12 v1 put a pause after pieces of about 4 words (9 in 29 s) and the owner heard it as choppy. Write the script so pieces are 6-9 words first (script-rules.md speaker moves; `formats_check.py copy` fails a script whose middle piece is under 5 words).

## Brand words said right *(owner, 2026-12-01)*
Before any voice call, swap each brand word for its approved spoken spelling in `_system/providers.json` `voice.pronunciation` (`status: approved`, field `tts_spelling`): only in the text sent to the voice tool, never in captions, cards or the cover. Eligoo: write "Eligoo", send "Ee-li-go" (said EE-li-go, ending "go"; owner picked it by ear from 13 samples). Template: `say_as()` in `03-creatives/reel/fl-12/_build/fl12_tarun.py`. A brand with no entry: ask the owner how the name is said before the first voiced post, record 2-3 spellings, and let the owner pick by ear.

## Music, used as it is (reels and stories, owner 2026-12-03)
Every post with a `"music"` (the form's Music field). `null`: skip this section; the post has voice and effects only. The song is never cut up, sped up, re-mixed or ducked: it starts at second 0, runs to the last frame at one steady lower volume, and only our cuts move. Python for every command: the sfx venv, `~/.claude-video-skills-data/soundeffects-venv/Scripts/python.exe`.
1. **Get the song** (prints `FILED asset_id=...`, which is `music.asset_id`):
   - *The source's music:* `reel_music.py add <source link> --workspace W --file <source video> --for-post` (this post only). Add `--keep-voice` when nobody talks or sings in the source.
   - *A pasted reel link:* `reel_music.py add <link> --workspace W` (it joins the brand's music set).
   - *An Instagram song or a song by name:* `fetch_song.py get "<song and artist>"`. *From the list:* it already has an `asset_id`.
   - `reel_music.py` looks for the clean original song first and starts it at the part the reel used. When the reel has only "original audio" or the song cannot be found, it uses the reel's own sound with the voice removed: that reel's sound effects stay in it, and a trace of the voice can. Say in the report which one it was.
2. **When:** after the voice is made, before the render.
3. **Code-built reel** (shots final in `presenter-plan.json`): `python <skills>/brand-edit/engine/beat_map.py fit <plan.json> --asset <asset_id> --words <words.json> --voice <voiceover.wav> --out <plan>.beat.json`. It moves each cut to the nearest half-beat only if that is within 0.15 s and not mid-word, repeats a short song from a bar start, writes the bed `<plan>.beat.music.wav` (reel time 0, the reel's length) and measures `music.gain_db` (14 dB under the voice, the level measured in competitor reels). Render with `<plan>.beat.json`.
4. **Any other reel, and a story** (the cuts are already made): `beat_map.py bed --asset <asset_id> --dur <seconds> --voice <voiceover.wav> --out <bed.wav>`; it prints the volume to mix at. Without a voice leave `--voice` out: the music is then the main sound.
5. **Final mix:** `brand-sound-effect` "Final mix with the music bed", with this bed and this gain; `qa_mix.py` decides.
6. **Record** in the post file: `music.bpm`, `music.song_start_s`, `music.gain_db`, for a fitted plan `music.cuts_on_grid` (e.g. "17/19"), `music.loop_bars`, `music.steady`. Say in the report: a song that is not `steady`, any `unsnapped_cuts`, and that no one has heard the mix before the finished post.
