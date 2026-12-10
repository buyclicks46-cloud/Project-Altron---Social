# Generation providers — adapter reference

Read by the render skills (via render-flow.md step A) and by /render-provider setup: only the section for the brand's chosen provider. Nothing in SKILL.md names a provider or model; everything provider-specific lives here, so adding a platform means adding a section, not editing the skill.

**Standing rule (the owner, 2026-09-19):** never hardwire one provider. Eligoo uses fal.ai, Higgsfield and Muapi, and clients may bring their own platform. Model names below are **examples to verify at setup**, not defaults to trust. Catalogs change monthly.

## Contents
- [The contract every adapter fills](#contract)
- [_system/providers.json (render section) (per brand)](#config)
- [fal.ai](#fal)
- [Higgsfield](#higgsfield)
- [Muapi](#muapi)
- [HeyGen (AI presenter)](#heygen)
- [Manual / client's own platform](#manual)
- [Adding a provider](#adding)

---

<a id="contract"></a>
## The contract every adapter fills

The four render skills (reel, story, carousel, poster) need at most these operations. An adapter is just "how to do these on platform X":

| Op | Input | Output | Used by |
|---|---|---|---|
| `t2i` text-to-image | prompt, aspect | image | reel/story keyframes, poster |
| `i2i` image-to-image | prompt + reference image(s), aspect | image | carousel slides, poster with a reference |
| `i2v` image-to-video | start image, motion prompt, duration, aspect; **end image** if supported | clip | reel scenes, story |
| `avatar` face + voice file = talking clip | one saved presenter, the reel's own voice file, 9:16 | clip of that person saying it | `/brand-edit`, only for `talking-head-render` reels. Its settings are the separate `avatar` section of `_system/providers.json`, so it never changes the brand's render platform |
| `upload` | local file | hosted URL | any i2i/i2v whose reference is a local file (style ref, logo) |
| `poll` | job/request id | status + result | async platforms |
| `balance` | none | credit balance | optional. Without it, spend is reported as "N jobs, see the provider dashboard", never estimated |

**Reference-count limits matter for i2i.** Some endpoints take one source image, others several. Record `max_refs` in the config. With one slot, pass the most important reference (carousel: the style reference for slide 1, then slide 1's output for slides 2–5, which keeps the set consistent) and describe the rest (logo placement) in the prompt.

Whatever the platform, outputs are saved under the fixed filenames in the render pack (`{item}_{name}.png`, `{item}.mp4` in `_system/render/{stem}/`). That is what makes providers interchangeable: the finishing scripts only look at filenames.

---

<a id="config"></a>
## _system/providers.json (render section) (per brand, in the brand workspace root)

Asked once per brand (by /render-provider), then reused by all four render skills.

```json
{
  "provider": "fal | higgsfield | muapi | manual | <client platform name>",
  "access": "mcp | api | manual",
  "credentials_env": "FAL_KEY",
  "spend_unit": "USD | credits | null",
  "text_to_image":  { "model": "<id>", "notes": "" },
  "image_to_video": { "model": "<id>", "end_frame_param": "end_image_url | last_image_url | tail_image_url | null",
                      "durations": [5, 10], "fallbacks": ["<id>", "<id>"] },
  "image_to_image": { "model": "<id>", "max_refs": 1, "fallbacks": [] }
}
```

- `alternatives` (optional): other platforms set up for this brand, keyed by name, same fields. Render skills use the top-level provider only; switching = moving an alternative up.
- `end_frame_param: null` means the model is start-frame-only. Every scene then gets `end_frame_honoured: false`, and the report says so.
- `durations`: the lengths the model accepts. Request the smallest one ≥ the scene duration; `assemble.py` trims or pads to the storyboard timeline.
- Credentials live in the workspace `.env` (per the WAT rules), never in this file and never echoed.

---

<a id="fal"></a>
## fal.ai

**Access:** REST queue API. Use `scripts/fal_run.py` to run a whole render pack (it submits, records the job id in the manifest *before* waiting, polls, downloads, and skips any file already on disk, so a crash or timeout resumes without paying twice). `scripts/fal_queue.py` is the one-job manual client. **Tested live 2026-10-18** (poster, 5-slide carousel, story, 5-scene reel for a client run).

- Auth: `FAL_KEY` in env or the workspace `.env`, header `Authorization: Key <FAL_KEY>`. Never print it, never paste it in chat or commit it. Test it with the poster (a single image) before submitting a long job: an invalid key returns `401 invalid key credentials` and costs nothing.
- Run a pack: `python fal_run.py _system/render/{stem}/render.json [--only <item_id>] [--images-only]`. `--images-only` renders the stills so you can review them before paying for video.
- Field names come from `_system/providers.json` (`render` section), never from the script. Read the model's schema first: `https://fal.ai/api/openapi/queue/openapi.json?endpoint_id=<model_id>` lists every input field, enum and default. Do not guess.
- Local reference files go in as data URIs; an earlier output (`@item/name`) goes in as its fal URL.
- No balance call exists: report job count and "see the fal dashboard", never an estimate.

### Config fields the runner reads

```json
{
  "provider": "fal", "access": "api", "credentials_env": "FAL_KEY", "spend_unit": "USD",
  "text_to_image":  { "model": "fal-ai/gpt-image-2", "size_field": "image_size",
                      "sizes": { "3:4": {"width": 1104, "height": 1472}, "9:16": {"width": 1152, "height": 2048} },
                      "extra": { "quality": "high", "output_format": "png" } },
  "image_to_image": { "model": "fal-ai/gpt-image-2/edit", "image_field": "image_urls", "image_field_is_list": true,
                      "size_field": "image_size", "sizes": { "3:4": {"width": 1104, "height": 1472}, "9:16": {"width": 1152, "height": 2048} },
                      "aspect_field": null, "extra": { "quality": "high", "output_format": "png" } },
  "image_to_video": { "model": "fal-ai/minimax/hailuo-03/image-to-video", "start_field": "image_url", "end_frame_param": "end_image_url",
                      "durations": [5,6,7,8,9,10,11,12,13,14,15], "duration_as_string": false, "extra": { "resolution": "2K" },
                      "fallbacks": [ { "model": "fal-ai/kling-video/v2.5-turbo/pro/image-to-video", "start_field": "image_url",
                                       "end_frame_param": "tail_image_url", "durations": [5,10], "duration_as_string": true, "extra": {} } ] }
}
```

- `sizes` maps each canvas ratio to what the model accepts. GPT Image 2 needs both sides to be multiples of 16 (max 3840, ratio <= 3:1), so 3:4 is 1104x1472 and 9:16 is 1152x2048. `finalize_images.py` and `assemble.py` check the aspect; `assemble.py` scales video to 1080x1920.
- `image_field_is_list`: some edit endpoints take `image_urls` (a list), others `image_url` (one value).
- `aspect_field`: null when the model takes a size instead of an aspect ratio; some models (Kling, Hailuo) follow the start frame and take no aspect field at all.
- `fallbacks` in `image_to_video` are full objects with their own field names (the runner rebuilds the request for each), tried in order on a hard API error (render-flow section D).
- `end_frame_param` null means the model is start-frame only. The runner then records `end_frame_honoured: false`.

### Models verified on 2026-10-18 (catalogs change monthly: re-check the schema before reuse)

| Op | Model | Notes |
|---|---|---|
| t2i / poster, keyframes | `fal-ai/gpt-image-2` (also `openai/gpt-image-2`) | OpenAI's newest image model on fal. Strong text rendering. |
| i2i / carousel slides, edited end frames | `fal-ai/gpt-image-2/edit` | `image_urls` list; keeps layout and style of the reference. |
| i2v / reel scenes, story | `fal-ai/minimax/hailuo-03/image-to-video` (MiniMax Hailuo 03, "H3") | `duration` is an integer 5-15; 2K only; `end_image_url` honoured; aspect follows the start frame. About 5 minutes per clip. Marked early access on fal. |
| i2v fallback | `fal-ai/kling-video/v2.5-turbo/pro/image-to-video` | `tail_image_url`, duration "5" or "10". (Kling 2.1 pro is deprecated.) |
| Voiceover | `fal-ai/minimax/speech-2.6-hd` | `prompt` = text, `output_format: "url"`, `voice_setting.voice_id` (default `Wise_Woman`). Returns `audio.url` and `duration_ms`. |
| Older, still listed | `fal-ai/ideogram/v3` (t2i, `image_size` preset), `fal-ai/flux-pro/kontext` (i2i, `aspect_ratio`) | Worked on paper; not used live. |

<a id="higgsfield"></a>
## Higgsfield

**Access:** REST API, `scripts/higgsfield_rest.py`. Written from docs.higgsfield.ai (`/docs/llms-full.txt`) on 2026-12-01 and run only against a fake server. Upload and estimate ran live 2026-12-01; **submit and poll are not tested live**: do a 1-item pilot first. Without a key, use the **manual** path (the web app runs the render pack).

- Auth: `HIGGSFIELD_API_KEY=<key id>:<key secret>` in the workspace `_system/.env`; header `Authorization: Key <id>:<secret>`. Keys: https://console.higgsfield.ai (the secret is shown once). Never print it.
- Base `https://api.higgsfield.ai`. The model id is the endpoint path.
- **Upload:** `POST /files/generate-upload-url` `{"content_type"}` -> `upload_url`, `upload_headers`, `public_url`; `PUT` the bytes (no key). `higgsfield_rest.py <ws> upload <image>`.
- **Price first:** `POST /estimate/{model}` with the job body -> `{"usd"}`, or for video models `{"type": "description", "pricing_description"}` (a per-second rate to multiply; live 2026-12-01). `higgsfield_rest.py <ws> estimate <model> <body.json>`. The docs publish no per-model video prices.
- **Submit:** `POST /{model}` -> `request_id`, `status: queued`; header `Idempotency-Key`. `higgsfield_rest.py <ws> submit <model> <body.json>`.
- **Poll:** `GET /requests/{id}/status` -> `queued` / `in_progress` / `completed` / `failed` / `nsfw` / `canceled`; video in `video.url`, images in `images[].url`. Files kept 7 days: download at once. `higgsfield_rest.py <ws> poll <id> --wait`.
- **Cancel:** `POST /requests/{id}/cancel`, only while queued. **Balance:** no endpoint found. Failed and nsfw jobs are not charged.

Image to video (read 2026-12-01; re-check before reuse). None of these documents an `aspect_ratio` field: send a 9:16 start frame.

Live rates 2026-12-01, USD per second: seedance-2.0 480p 0.0804, 720p 0.1735, 1080p 0.4293; wan 2.7 720p 0.075, 1080p 0.1125; kling 3.0 turbo 720p 0.0839, 1080p 0.1049.

| Model path | End frame | Duration (s) | Resolution |
|---|---|---|---|
| `bytedance/seedance-2.0/image-to-video` | `end_image_url` | 4-15 | 480p-4k; `generate_audio` defaults true, send false |
| `wan/v2.7/image-to-video` | `end_image_url` | 2-15 | 720p, 1080p |
| `kling-video/v3.0-turbo/image-to-video` | none | 3-15 | 720p, 1080p |
| `kling-video/v3.0/std/image-to-video` | `last_image_url` | 3-15 | no field; `sound` defaults on |
| `minimax/h3/image-to-video` | `end_image_url` | 5-15 | 2K only (summary read, unverified) |

<a id="muapi"></a>
## Muapi

**Access:** MCP, connected (tools `mcp__claude_ai_Muapi__*`).

| Op | Tool |
|---|---|
| t2i | `muapi_image_generate` (`prompt`, `model`, `aspect_ratio`, `num_images: 1`) |
| i2i | `muapi_image_edit` (`prompt`, `image_url`, `model`, `aspect_ratio`). **One `image_url` only**, so `max_refs: 1` |
| upload | `muapi_upload_image` (`image_base64`, `filename`) returns a hosted URL for local refs |
| i2v | `muapi_video_from_image` (`image_url`, `prompt`, `duration`, `aspect_ratio: "9:16"`, plus `last_image_url` for first/last-frame models or `end_image_url` for start/end models) |
| poll | `muapi_predict_result` (`request_id`) |
| balance | `muapi_account_balance` |

**REST API (tested live 2026-11-17, Eligoo fl-01: 10 frames + 5 clips).** Use it instead of the MCP when a call needs a field the MCP does not expose (resolution such as `480p`, several `images_list`) or a local file upload. `access: "api"`, `credentials_env: MUAPI_KEY` in the workspace `_system/.env`. Header `x-api-key`. Base `https://api.muapi.ai/api/v1`.
- **Upload (free):** `POST /upload_file`, multipart field `file` → `{"url": "https://cdn.muapi.ai/..."}`. `scripts/muapi_rest.py <ws> upload <file>`.
- **Submit:** `POST /{model}` with a JSON body → `{"request_id", "status", "cost": {"amount_usd"}}`. The charge is in the response: log it with the id before waiting. `scripts/muapi_rest.py <ws> submit <model> <body.json>`.
- **Poll:** `GET /predictions/{request_id}/result` → `status` (`processing` / `completed` / `failed`) and `outputs[]` (CDN URLs, kept 30 days). `scripts/muapi_rest.py <ws> poll <id> --wait`.
- **Image edit** `minimax-h3-image-edit`: body `prompt`, `images_list` (1-16 URLs), `resolution` (`1K`/`2K`/`4K`), `output_format`. No `aspect_ratio` field: the output keeps the first image's aspect, so put a local reference on a 1080x1920 canvas first. 1K output was 768x1360. Charged USD 0.038 (listed 0.03 + 0.008 per input; 0.046 with two inputs).
- **Image to video** `minimax-h3-max-image-to-video`: body `prompt`, `image_url`, optional `end_image_url`, `resolution` (`480p`/`768p`/`1080p`, default 768p), `duration` (5-15 s). 480p, 6 s charged USD 0.30, 5 s USD 0.25 (about USD 0.05 a second); the clip came out 480x832 and a little longer than asked (6.6 s for 6). `assemble.py` trims to the timeline.
- **TLS on this PC:** Python's default CA store rejected `api.muapi.ai` (certificate expired). The scripts verify against `certifi` instead; never disable verification.
- Real spend = the balance before and after (`muapi_account_balance`), or the `cost` fields.

- **MAGI-2 reference** `magi-2-reference-to-video` (live 2026-12-01): `prompt` naming `@image_1`, `@video_1`; `images_list`, `videos_list`, `duration`, `aspect_ratio: "9:16"`, `generate_audio: false`. 5 s charged USD 0.50 with a 5 s reference video; came back 1080x1920 and followed a Blender block-out's camera move closely.
- **MAGI-2** `magi-2-image-to-video` (live 2026-12-01): body `image_url`, `prompt`, `duration` (4-30), `generate_audio` (default true), optional `last_image`, `aspect_ratio`. 5 s charged USD 0.50, ready in about 3 minutes, 25 fps, 5.2 s long. A 9:16 start frame (941x1670) sent with `aspect_ratio: "9:16"` still came back **1920x1080** with the sides invented: check the shape of every output.

Examples seen in its catalog 2026-09-19 (verify): first/last-frame `seedance-2.5-first-last-frame-1080p`, `vidu-q3-turbo-first-last-frames` (`last_image_url`); start/end `flux-3-start-end-to-video` (`end_image_url`); start-only `kling-v2.6-pro-i2v`. t2i `gpt-image-2`; i2i `gpt-image-2-image-to-image`, `nano-banana-pro-edit`, `flux-kontext-pro-i2i`. **No text-to-speech** in its audio catalog.

<a id="heygen"></a>
## HeyGen (AI presenter)

**One job only: `avatar`, a face + the reel's own voice file = a talking clip.** Added 2026-12-03. **Not tested live yet:** the tool names and limits below were read from the connector that day; no clip has been made. The first clip is the pilot.

**Access:** the HeyGen connector (no key). Find its tools by name (`create_video_from_avatar`, `get_video`, ...); the prefix differs per PC. Settings: `_system/providers.json` `avatar`, written by `scripts/avatar_clip.py` (its header lists every command and exit code).

**Use only `create_video_from_avatar` with the voice file.** Never `create_video_agent` or HeyGen's own `heygen-video` skill: they treat the script as a concept to reword and bring their own named styles, so the QA'd words and the brand look are lost. Never send `script` or `voiceId`: the brand voice is already in the file. No HeyGen captions, music or logo: the edit adds the brand's.

**One clip, in order**
1. The voice file is finished and checked (`references/voice-and-sound.md` in fastlane). The voice comes **before** the picture in this mode.
2. Read `get_account_info`: plan, clips or credits left. Not enough = stop and say what is left.
3. **Cost approval, every clip.** A fast-lane post: the form's cost tick (`spend_approved.avatar_seconds`) is the approval. Any other post: show this card and wait for an explicit yes.
   ```
   Needs approval:
   Action:        Make 1 AI presenter clip for {post_id} on HeyGen
   Current state: voice ready, {n} s; no presenter clip made
   Proposed:      {presenter name} ({stock | invented | real person, consent on file}) speaks it, 9:16, {resolution}
   Blast radius:  1 clip of {n} s from the HeyGen plan; not refundable. Left now: {from get_account_info}
   Risk:          low: nothing is published. The voice file is uploaded to HeyGen
   Reply "approve", "edit", or "reject".
   ```
   Never turn credits into money unless the account itself shows the price.
4. `python avatar_clip.py gate <ws> <post_id> --voice <file> --lang <en|ta|..> [--approved-seconds N]`. Only exit 0 (`GO`) allows the call. It checks the presenter, the consent, the approved seconds, today's cap (`routine.json` `caps.max_jobs.avatar`; only the owner raises it) and that this voice was not already sent.
5. Upload the voice (free): `create_asset_upload_batch` (filename, `audio/wav` or `audio/mpeg`, exact size in bytes), PUT the file to the returned address with the returned headers, `complete_asset_batch`, then `get_asset_batch` until completed: the item's `video_id` is the asset id.
6. `create_video_from_avatar`: `avatarId` from the gate, `audioAssetId`, `aspectRatio: "9:16"`, `fit: "cover"`, `title` as the gate printed it. Leave `engine` unset and `resolution` unset (1080p; the Free plan gives 720p). Calm brands: `motionExpressiveness: "less"`.
7. **At once:** `avatar_clip.py submitted <ws> <post_id> --voice <file> --video-id <id>`. Then `get_video` every 30 s. Never send again to check progress.
8. Download the finished clip, then `avatar_clip.py finish <ws> <post_id> --voice <file> --clip <file> --out 03-creatives/reel/{post_id}/reel_{post_id}_{date}_presenter.mp4`. It refuses a wrong shape or length and puts the brand's own voice file back as the sound.
9. **Look at it** (frames across the clip): one face throughout, normal hands and teeth, nothing cut off, room for captions, no HeyGen watermark. A watermark (Free plan) = a test clip only, never a client post. Lips can only be judged by a person watching: ask the owner, then record it with `avatar_clip.py lipsync <ws> <lang> pass|fail`. Until a language says pass, its clips are tests.

**Failed job:** give HeyGen's `failure_message` and stop. A new try is a new approval.

<a id="manual"></a>
## Manual / client's own platform

Always available. It's the fallback for every other adapter and the default for any platform without API/MCP access.

1. Hand the user `_system/render/{stem}/renderpack.md`. Per item it has every prompt, the reference images, the duration, and the exact filename to save each output under.
2. They run it anywhere (web UI, the client's own tool, a freelancer) and save the outputs under those names. For video kinds only the clips are required; keyframes are optional.
3. The render skill runs its finishing script (`assemble.py` / `finalize_images.py`). Both refuse and list anything missing, so a half-finished handback can't be finished by accident.

No approval card is needed for the manual path, because this skill spends nothing. Spend is the user's, in their tool.

<a id="adding"></a>
## Adding a provider

Add a section with: access method (MCP/API/manual), auth env var, the call for each op in the contract table, the end-frame field name, accepted durations, how to read balance (or "none"), and "tested on YYYY-MM-DD" once a real job ran. Until that date is filled in, treat the adapter as untested and do a 1-item pilot first.
