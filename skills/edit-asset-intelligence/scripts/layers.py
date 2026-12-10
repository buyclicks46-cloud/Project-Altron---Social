"""Which of the 11 master reel layers a USABLE library file belongs to, and whether that layer is Now or Later. Stdlib only.
Layout of the one sorted folder:  1 Usable\\<Now|Later>\\<layer folder>\\<original sub-path>   |   2 Not usable\\<original sub-path>   |   3 Processable\\<original sub-path>
11 layers: 1 Base, 2 Grade, 3 Transition, 4 Overlay, 5 VFX, 6 Motion graphics, 7 Captions, 8 Brand lock, 9 Voice, 10 Music, 11 SFX. 0 = fits none (tutorials, unknown: check by hand).
Layer 12 Ambience was removed 2026-11-23 (owner): ambience / room-tone files now sort as plain SFX.
Now = the active layers (1, 6, 7, 8, 9, 11 = Base, Brand graphics, Captions, Voice, SFX). Later = 2, 3, 4, 5, 10 and 0 (grade, transition, overlay, VFX, music retired 2026-11-05)."""
import re
from pathlib import Path

L0 = "0 Other (check)"
L1, L2, L3, L4, L5, L6 = "1 Base", "2 Grade", "3 Transition", "4 Overlay", "5 VFX", "6 Motion graphics"
L7, L8, L9, L10, L11 = "7 Captions (fonts)", "8 Brand lock", "9 Voice", "10 Music", "11 SFX"
LAYERS = [L0, L1, L2, L3, L4, L5, L6, L7, L8, L9, L10, L11]
PHASES = ("Now", "Later")
NOW = {L1, L6, L7, L8, L9, L11}
def phase_of(layer): return "Now" if layer in NOW else "Later"
AUDIO = {".wav", ".mp3", ".aac", ".flac", ".ogg", ".m4a", ".aif", ".aiff"}
IMG = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
FONT = {".ttf", ".otf", ".woff", ".woff2"}
VECTOR_OR_TEMPLATE = {".mogrt", ".aegraphic", ".eps", ".svg", ".ai", ".psd"}
TEXT_PACK_WORDS = ("text preset", "text presset", "text animation", "text trendy", "preset pack", "mogrt")   # some pack names are misspelt ("Presset")

def layer_of(rel):
    s, e = str(rel).replace("\\", "/").lower(), Path(rel).suffix.lower()
    if re.search(r"/help/|tutorial", s): return L0
    if re.search(r"bgm|music", s): return L10
    if e in AUDIO:
        if re.search(r"(^|/)(voice|voiceover|voice over|voice-over|vo|narration|narrator)(/|$)", s): return L9     # a FOLDER named voice, not a sound called "Voices - Impact Hit"
        return L11
    if e in {".cube", ".3dl", ".look"}: return L2
    if e in FONT: return L7
    if re.search(r"(^|/|[ _-])logo", s): return L8
    if e in VECTOR_OR_TEMPLATE or any(w in s for w in TEXT_PACK_WORDS): return L6
    if e in IMG and "paper" in s and "transition" in s: return L4                    # paper-transition PNG textures are overlay stills
    if "transition" in s: return L3
    if re.search(r"overlay|leak|dust|grain|flare", s): return L4
    if re.search(r"glitch|vfx", s): return L5
    return L0

def selftest():
    cases = {"Now/50+ SFX/FREE 50+SFX/Camera Shutter/a.mp3": L11, "Later/30+ Cinematic LUTs/LUTs/x.cube": L2, "Later/300 Transitions/(Footage)/Clips/Block 01.mp4": L3,
             "Now/100+ Copyright-Free Viral BGM/Chill/a.mp3": L10, "Now/60+ Modern premium fonts/a.otf": L7, "Bounce Text Preset Pack/a.mogrt": L6, "SaaS Animation Text Presset Pack/a.mogrt": L6,
             "Text preset previews/Bounce/a.mp4": L6, "paper-transitions-for-premiere-pro/Paper Transitions for Premiere Pro/assets/01 paper.png": L4, "paper-transitions-for-premiere-pro/Help/tutorial.mov": L0,
             "x/voice/line1.wav": L9, "SFX Collection/Hits/Voices - Impact Hit.wav": L11, "x/ambience/room.wav": L11, "brand/client-logo.png": L8, "x/glitch/g.mp4": L5, "mystery.bin": L0}
    for rel, want in cases.items(): assert layer_of(rel) == want, (rel, layer_of(rel), want)
    assert [phase_of(l) for l in (L11, L6, L7, L2, L3, L4, L5, L10, L0)] == ["Now", "Now", "Now", "Later", "Later", "Later", "Later", "Later", "Later"]
    print("layers selftest OK:", len(cases))

if __name__ == "__main__": selftest()
