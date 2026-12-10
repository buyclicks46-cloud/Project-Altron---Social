# Sarvam voice API (as used 2026-11, verified live)

Base `https://api.sarvam.ai`, header `api-subscription-key: <key>`. The key lives in the client's `.env.local` as `SARVAM_API_KEY`. `scripts/voice_lib.py` wraps all of this; read this only when a call fails.

| Call | Fields | Result |
|---|---|---|
| `POST /voices/create` | multipart: `name`, `language` (`ta-IN`), `file` (wav, 12-15 s, 24 kHz mono) | JSON `data.voice_id` |
| `POST /voices/clone` | multipart: `voice_id`, `text`, `language_code`, `pace` | JSON `audio_b64` (24 kHz wav) |
| `DELETE /voices/delete/{id}` | none | HTTP 204 |
| `GET /voices` | none | `data.voices`, `data.total` |
| `POST /speech-to-text` | multipart: `file`, `model=saaras:v3`, `mode=codemix` | JSON `transcript`; sync API caps at 30 s of audio (HTTP 400 above it) |

## Things that bit us
- `pace` is accepted on `/voices/clone` though the overview page does not list it. It is not linear (1.2 vs 1.4 changed speed by more than the ratio), so verify rather than compute.
- Send text from a file (`text=<file` in curl) so Tamil script survives. Use `language_code=ta-IN` when the text is mostly Latin letters.
- One reply came back as truncated JSON ("Unterminated string"): retry the same call.
- One delete returned HTTP 000 (network drop) and left the voice behind: always retry delete, then check `GET /voices` for the id.
- The docs call voice cloning beta and the plan limits the number of stored voices (Starter: 50). Creating a voice per run and deleting it keeps the account at zero.
- urllib uploads of ~1 MB failed with SSL EOF on Windows; curl worked, which is why the scripts shell out to curl.
- On Windows print with UTF-8 (`PYTHONUTF8=1` or `reconfigure`), or Tamil text raises `UnicodeEncodeError`.
- The transcriber writes English words in Latin script whatever the clone said, so it cannot confirm English pronunciation (it also misheard the original human recording: "Bunk" as "Bank").
