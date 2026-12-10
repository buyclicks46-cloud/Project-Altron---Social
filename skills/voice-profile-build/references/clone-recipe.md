# Clone recipe (from the 2026-11-09 benchmark, a client's original voiceover)

Test: clone from the first 13 s of a real recording, voice the held-out phrases, compare to the real speaker.

| Finding | What we do |
|---|---|
| Raw clone was 33% slower than the speaker and added pauses inside phrases | Use `pace` (start 1.2), then drop pauses over 0.12 s (keep 0.05 s) |
| Voice colour distance barely moves with any setting (80 vs 94 baseline for unrelated speech); intonation match stays low (about 0.3) | Do not promise "sounds exactly like". Report measurements only |
| Global pitch shift: per-phrase offsets ranged -4 to +2 semitones with no bias | Never apply one |
| Extra treble made brightness closer but voice distance worse | Never apply it |
| Romanised text instead of Tamil script was no better | Send Tamil script with English words in Latin |
| Very short phrases (under 2.5 s) stay 1.2-1.3x slow | Report line timing; do not stretch audio more than about 5 percent without asking |

## Reference clip
12-15 s of continuous speech, one speaker, no music, peak -3 dB, 24 kHz mono wav. `enroll.py` picks the stretch with the least silence, not necessarily the start.

## Pace calibration (enroll.py)
Clone the reference's own transcript sentence by sentence at pace 1.2 (the validated default), compare total speaking time (silence excluded) with the original, and move the pace by interpolation (up to 3 tries) only if the ratio is outside 0.85-1.15.

Why so loose: measured on the client recording, the same speaker was 14% fast on the first 13 s and 12% slow on later phrases at pace 1.2, and the speech-time figure moves a lot with the silence threshold (11.2 s at -35 dB vs 8.4 s at -20 dB on the same clip). A tighter target only chases that noise. A first version aimed at 1.00 and drifted to pace 1.03-1.09, which made the track about 2 s longer than the approved 1.2 version. The reference text was heard by the clone, which flatters the result slightly. If lines still come out slower or faster than wanted, `/voiceover-render --pace` overrides the saved value for one run.

## Per-line polish (voice_lib.polish)
`silenceremove` (stop 0.12 s, keep 0.05 s, -40 dB) then `loudnorm` to -20 LUFS, true peak -2. Lines joined with 0.35 s gaps.
