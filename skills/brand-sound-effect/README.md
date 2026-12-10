Fork of ../soundeffects-claude-code. v3 (2026-11-06): six-step sound-designer flow (moments, pick from the whole edit-asset library, earshot listening, Openverse / code-made fallback, placement under the voice, QA, report). See SKILL.md.

Self-tests (torch venv): `cd engine; python build_sfx_track.py --selftest; python cues_to_events.py --selftest; python doctor.py`.

Engine: moments.py, pick_sounds.py (+ listen.py, openverse.py, gen_sound.py), build_sfx_track.py, qa_mix.py, report.py, pool.py (shared). transcribe.py and cues_to_events.py are unchanged from v2 apart from the 0.5 s gap.
