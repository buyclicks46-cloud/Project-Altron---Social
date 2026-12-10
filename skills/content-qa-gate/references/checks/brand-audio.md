# Check sheet: brand-audio

**Files on the slip:** `01-brand/{slug}-brand-audio.md` (not `_system/providers.json`: other steps change that file)
**Sources:** `01-brand/audio/voice-options.json` (the voices that exist), `_system/providers.json` (`voice` and `sound`: what is really used), `01-brand/{slug}-onboarding-intake.json` (`audio.voice_route`, voice picks, market), `01-brand/{slug}-brand-dna.md`

1. **The voice in use exists.** Its id is in `voice-options.json`, and the name belongs to that id. It is the voice in `providers.json` (same provider, same id): that is the one people will hear.
2. **It can speak.** For ElevenLabs its `usable_by_api` is true. If not, the file says that it needs a paid plan and it is not the voice in use.
3. **Suggested voices exist too**, with the right ids, and each reason uses labels that the voice really has in `voice-options.json`. Sarvam speakers come with no description, so any statement about how one sounds (warm, deep, young, a man) is invented. "Tried before" or "passed a check" is fine when the list says so.
4. **The route is the owner's choice** from the intake. Route clone: the file has the recording plan, and a library voice stands in as provisional until the client's own voice profile is approved. That is correct, not a contradiction.
5. **Provisional or approved.** `approved` only when a file holds the owner's choice of that voice. Provisional is the normal result.
6. **More than one voice** only when the owner named the characters.
7. **The sound line matches** `providers.json` `sound`. Preview files that the table names exist in `01-brand/audio/samples/`.
8. **The brand name's pronunciation**: when any file says how the name is spoken, the audio file gives it the same way. No file says it: a note for the owner, never a fault.
