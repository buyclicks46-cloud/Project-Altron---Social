# The post file and the ManyChat DM file

*Side file of `fastlane`, moved word for word from its SKILL.md on 2026-12-09 (quality-agents plan step 5). Opened by: Phase 1, step 6 (Write the post files).*

```json
{"id": "fl-02", "type": "carousel", "fastlane": true, "created": "{date}", "source_group": "src-03",
 "source": {"src": "src-03", "kind": "instagram reel", "url": "", "file": "", "handle": "@{owner}", "plays": 0,
            "framework_name": "", "points": [], "why_it_worked": "", "dropped_points": []},
 "fidelity": "faithful", "clash_fixes": [{"source": "", "new": ""}],
 "factual": true, "live_numbers": [{"source": "", "live": "", "said": "", "url": ""}],
 "style_notes": "", "format_tag": "", "framework": "extracted: {name}", "hook_pattern": "", "hook_bank_id": "",
 "hook": "", "body": "", "cta": "",
 "slides": [{"n": 1, "headline": "", "body": ""}],
 "script_beats": {"hook": "", "context": "", "escalation": "", "turn": "", "resolution": ""},
 "reel_mode": "brand-video-render", "reel_build": "code", "talking_look": "", "filming_note": "", "voice": {"language": "", "who": ""},
 "style_from": "brand | source | reel", "style_reel": "", "style_map": "",
 "caption": "", "hashtags": [], "engagement_mechanic": "", "scheduled_date": null,
 "qa_gate": {"result": "PASS", "score": 0}}
```

`factual` and `live_numbers` only when the source is factual. Keep only the keys a format uses: `slides` for a carousel; `script_beats`, `reel_mode`, `filming_note`, `voice` and `style_from` for a reel (`style_reel` and `style_map` only with a borrowed style); `hook`, `body` and `cta` for a poster and a story (plus `voice` for a story with a voiceover, `"voice": null` for music and text only); `music` and `music_job` for a reel or a story. Posts from one source share `source_group`.

**Free resource sent by ManyChat** *(owner, 2026-11-21)*: when the post's ask is "comment WORD" for a free resource, put the resource in a Google Doc made public, view only (`drive_sync.py doc ... --public`), and write `04-delivery/fastlane/{post_id}-manychat-dm.md` in exactly 4 parts, for the owner to paste:
1. **Opening DM**: thanks for commenting, what they get, one line on where to start. No link.
2. **Button**: unlocks the second message, e.g. "Get the 20 tools".
3. **Second message**: one line on how to use the resource. No link in the text.
4. **Button**: opens the Doc link, e.g. "Open the 20 tools". The only place the link appears.

Say the trigger word, keep one emoji at most, and keep the brand's usual ask (e.g. DM DEMO) inside the Doc, not in the DM.
