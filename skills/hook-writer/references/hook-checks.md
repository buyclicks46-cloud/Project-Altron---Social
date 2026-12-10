# Hook checks: the one opening standard

**Every reel, every mode, main pipeline and fast lane.** Whoever writes, builds or checks a reel uses this file (owner, 2026-11-27: "killer hook across all reel formats, modes, fast lane, main pipeline").

*Added 2026-11-27 (owner). Ideas from Kallaway, "How to create hooks better than 99% of people" (https://www.youtube.com/watch?v=nok9rnFQcb4), in our words. One creator's advice, not tested on our brands.*

**What wins when they disagree:** the brand's owner-approved performance feedback, then `conductor/references/script-rules.md`, then the hook bank entry, then this file. The video's advice to break the hook into very short clipped sentences is **not** used: our spoken hook stays one complete sentence. A repurposed post keeps its source's order; these checks change wording and the picture, never the order of its points.

## 0. The order of work

1. **Write 3 hooks** with 3 different patterns. Score each 0-5 on: bank strength; the brand's own results for that pattern; names the ICP's pain or want in the first words; plain and within its length limit; the reel really delivers it; **a real picture you already have or can build shows it**; **all five hook layers (section 6) can be filled**. Highest total wins. A winner scoring under 3 on any line is rewritten.
2. **Write the plan into the post** as `opening`: `{"picture": "the one thing on screen at 0.0 s", "motion": "what moves in the first second", "on_screen": "5 words or fewer", "sound": "first sound", "verbal": "the spoken hook line", "narrative": "the moment or conflict it drops into, 12 words or fewer", "lead": "visual | verbal | textual | audio | narrative"}`. `picture` + `motion` are the visual layer, `on_screen` the textual, `sound` the audio (section 6).
3. **Build the first 3 seconds from `opening`** before the rest of the reel.
4. **Check the finished file** (section 5). A fail goes back to the build; nothing is shown for approval until it passes.

## 1. Picture first

When the audience profile lists **What owners actually do**, the key visual is the moment from the post's behaviour row.

Before writing a line, name the **key visual**: the one real thing on screen in the first 3 seconds (a screen, a result, a demo, a motion graphic). Pick the hook line that this picture can show. No picture can show it: choose another angle or topic.

- **One message five ways:** spoken line, picture, on-screen text (3 to 5 words), sound and the moment it drops into all say the same thing (section 6).
- **Enough movement to stop a thumb,** not so much that the subject is lost.
- **Muted test:** with the sound off, the first frames still say what the reel is about.

## 2. The line

| Part | Check |
|---|---|
| Who | There is a clear subject, and where it fits it is **you / your business**, not "I" |
| Does | A plain action verb |
| Gets | An end result the ICP wants, or a loss they want to avoid |
| Against what | A contrast with what they believe or do today, said ("X, not Y") or obvious without saying |
| Optional | Proof or a time frame, only when the brand's files hold it |

## 3. First three lines (reels)

1. **Context:** the topic, and why this viewer should lean in.
2. **Turn:** a "but" that stops the easy guess.
3. **Snap:** the answer that points the other way.

Only where the post's framework allows it, and only when the body really delivers line 3. The first useful point comes in the hook or the line right after it where possible.

## 4. Four failures: fix before choosing

| Failure | Test | Fix |
|---|---|---|
| Late | The topic is not clear from the first sentence ("you won't believe this") | Move the topic to the first words |
| Unclear | It can be read two ways, or uses a term the ICP would not say | Plain words, active voice, a school child could repeat it |
| Not for me | The viewer cannot tell it is their problem | Name their situation with "you"; state the pain rather than ask it when feedback says questions lost |
| No pull | Nothing they believe is challenged | Add the contrast |

A well-known name or tool may be used as a comparison to explain something unfamiliar. Never in a way that suggests it endorses the brand.

## 5. The finished opening (every reel)

Script: `python <skills>/harness-layer/scripts/formats_check.py opening <final.mp4>`. FAIL = frozen first second or late sound. It writes `{name}_opening.jpg` (frames at 0, 0.3, 0.7, 1.2, 2.0 and 2.9 s). Look at it and answer each, yes or no:

| # | Question |
|---|---|
| O1 | At 0.0 s is there one big subject or a striking burst of picture movement? Not a blank page, an empty box, words only, or a small figure on empty space |
| O2 | Does something meaningful change in the first second? |
| O3 | One headline of 5 words or fewer, readable on a phone, by 0.5 s, with no second headline or sticker competing with it |
| O4 | Sound off: is the topic clear from these frames? |
| O5 | Does the picture show what the spoken line says? |
| O6 | Name all five layers in the first 3 seconds, from the sheet and a listen: what is seen moving (visual), the line said (verbal), the headline (textual), the first sound (audio), the moment or conflict it drops into (narrative). Any layer you cannot name is a no |
| O7 | Does `opening.lead` match the layer that really stops the thumb, and is it different from the previous reel's lead? (No previous reel: yes.) |

Any **no** is a fail. A mascot or presenter is never the only subject: the real thing the reel is about is the biggest element. A borrowed style keeps its own look but still answers O1 to O7.

## 6. The five hook layers (every reel, every mode, fast lane too)

*Added 2026-12-03 (owner): "we lack in hook, so all five types of hook in every video; a reel must not start with just one type."*

Every reel's first 3 seconds carry **all five** layers. They say one message; each does its own job:

| Layer | In the first 3 seconds it is | Plan field | How it is checked |
|---|---|---|---|
| **Visual** | a compelling picture, movement, gesture or action | `picture`, `motion` | script (frozen start) + O1, O2 |
| **Verbal** | the spoken line: a question, bold statement or story line, one complete sentence | `verbal` | length limit + O5 |
| **Textual** | the on-screen headline, 5 words or fewer, up by 0.5 s | `on_screen` | O3 |
| **Audio** | a sound that grabs: a hit, a voice change, an unexpected sound, or the music landing. Never silence, then voice | `sound` | script (sound by 0.5 s) + O6 |
| **Narrative** | the opening drops into a situation, conflict or gap the viewer wants resolved. Use the post's behaviour row moment | `narrative` | O6 |

- **Lead layer rotates.** `lead` names the one layer that carries the stop; the others support it. The same `lead` never opens two reels in a row, and no `lead` goes on more than a third of a month's reels. Read the previous reels' `opening.lead` (calendar JSON, or `02-content-plan/fastlane/*.json`) before choosing. Rotation wins over a bank pattern's usual habit.
- **The script checks the plan** *(2026-12-03)*: `formats_check.py copy <post file>` FAILS a reel dated from 2026-12-03 with an empty layer, a headline over 5 words, a `narrative` over 12 words, the same `lead` as the reel before it (by date, calendar and fast lane together), a reel before it with no `lead` on record, or a `lead` used too often that month (in a month of under 9 reels two are allowed). It reads the plan only; whether the finished reel really does it is O1-O7.
- **A `textual` lead still needs a real picture at 0.0 s.** Big words on a plain page with only the mascot fail O1; put the words over the real thing.
- **No layer is left empty to save time.** A reel mode with no voice writes `"verbal": "none (no voice)"`, and O6 accepts that for that mode only.
- **Build order:** the lead layer is built first and best; the other four are filled in the same first 3 seconds, not later in the reel.
- This does not lengthen the hook: five layers inside the same 3 seconds, same length limits.
- Not tested on results yet. Once enough reels carry `lead`, performance feedback reports the 3-second hold by lead layer and the bank weights it like a pattern.

**What this cannot do:** it removes weak openings; it cannot promise a hit. The proof is the 3-second hold in Insights, which performance feedback feeds back into the bank.
