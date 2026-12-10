# Spoken script rules (the default for every brand)

*Owner, 2026-11-27: default for the whole system, because the audience (ICP) is Indian.* Measured on 51 reels from three Indian-audience creators. **English sources from 2026-12-05 (owner): @100xengineers and @leadgenman only**; @thevarunmayya is dropped as a source (re-checked without him: middle sentence 14-15 words, 91-95% short words, And/So/But/Now 25%, about 214 words a minute, so the numbers below stand). Tamil and Tanglish scripts have their own section and sources (below). The numbers the script check uses live in `formats.json` → `script` (Tamil: `script.tamil`).

These rules decide **how a line is said**. The framework, the beats, the points and the claims stay as the writing skill sets them.

## Priority

*Owner, 2026-11-27.* **1. Performance feedback comes first.** The brand's own results, once the owner approves the change, replace any base here (length first of all).

**2. Then these rules (the creator study).** When these rules disagree with anything else about **how lines are said or how fast** (another pacing study, a reference reel, a borrowed style, a script framework, an older rule in any skill or brand file), these rules win.

- Pictures (shots, cuts, motion) still follow the video style and pacing work. They are fitted around the voice: never shorten, chop or speed up lines beyond these rules to suit a cut.
- A fixed clip length that the build needs (full AI video, 28 s) sets how many words fit.

## Reel length (a starting base, not decided)

| Reel | Length |
|---|---|
| Repurposed (fast lane, or a calendar post with `repurpose_of`) from a video | The source's own length. Miss none of its points. Word budget: source seconds x 215 / 60 (Tamil: x 170 / 60). If explaining a term needs more, run a little longer rather than drop a point. |
| Repurposed from an article, images or other non-video source | Set by the source's points. |
| Main pipeline (the brand's own monthly reel) | Under 40 seconds, about 140 words (Tamil: about 113). Too long: drop a point. |

Owner-approved performance feedback replaces these. A calendar post then carries `max_seconds` with the approved length. **One exception** *(owner, 2026-11-28)*: a **faithful repost** (`fidelity: faithful`, the default for every repost; see fastlane "Faithful repost") keeps its source's length up to 90 seconds, over performance feedback, and has no `max_seconds`.

## Where they apply

- **All of them:** every spoken script. Reel voiceover or talking-head lines, a voiced story, and any rewrite of those lines.
- **Rules 3, 5, 6, 7 and 9 also:** captions and slide or poster body copy.
- **Not:** text on screen (labels, slide headlines, poster and story hooks, cover text). That stays short.
- **Not:** a script the owner asked to copy word for word (`script_option` starts with `exact`).
- **Not:** a script written before 2026-11-27 that is already voiced, rendered or approved. Never rewrite it for these rules; if the check fails on it, report "older script" and carry on.
- **Tamil or Tanglish** (any Tamil letters in the script): the section "Tamil and Tanglish scripts" below replaces rules 1, 2, 3, 4, 11 and 12 and the spoken hook limit. Rules 5 to 10, the speaker moves and the read-aloud test still apply.

They replace any older length rule, including a "14 words or fewer" rhythm rule or an "8 words or fewer" spoken hook in a brand's hook bank or research file. Brand voice (Voice Register, Counter-Voice, Brand Word List, calibration rules) still decides which words are used.

## Rules

1. **One sentence, one thought, about 15 words.** In ten sentences: about two short (8 or fewer), three medium (9 to 15), four long (16 to 25), at most one over 25. A run of short broken lines is a fail.
2. **A breath about every 8 words.** Build a long sentence from small pieces, with a comma or a joining word between them.
3. **Everyday words.** About nine words in ten have one or two syllables.
4. **Join like speech.** About one sentence in four starts with And, So, But or Now.
5. **Explain a hard word in the same breath.** Plain meaning first and the name after ("...a file that remembers your clients. It's called memory."), or name, comma, meaning, or one plain defining sentence.
6. **Compare with something the viewer already touches:** a phone, an Excel sheet, headphones, a shop counter.
7. **One number a sentence,** with what it counts.
8. **Signpost before a change of direction:** "Here's how it works", "Let me explain", "But here's the catch".
9. **Name only what you explain.** A tool or term with no explanation is cut. In a repurposed reel, explain it instead: no source point is dropped.
10. **"You" where it matters:** the benefit and the ask. The rest may be about the thing, the person or "I".
11. **Few questions.** At most one in a script, unless the framework needs more.
12. **Speed: about 210 to 220 words a minute,** measured on the finished voice (a voice tool's pace setting is not linear, so measure). Transcribe the final mix to check that key words and the brand name are still clear; slow only the line that is not.

## Speaker moves: how the line carries the listener

*Owner, 2026-12-01: "competitors are the expert salespeople (what to sell); Indian speaker-creators are the voices Indians listen to (how it is said)."* Study of 104 reels: @leadgenman, @thevarunmayya (dropped as a source 2026-12-05; the moves stand on the others), @100xengineers (English) and @the_ai_dude, @iswaryaagp, @baskaranbuilds.tamil (Tamil with English words); `<client>/02-content-plan/_research/sentence-style/speaker-flow-study-2026-12-01.md` in the Eligoo workspace. The 12 rules above set sentence shape; these moves set flow. fl-12 (2026-11-30) passed the 12 rules and still failed the owner: it explained a framework in definitions and bolted the product on at the end.

**Write in two layers.** First the WHAT: angle, pain, proof and framework beats from the content strategy (the competitor study). Then say it with these moves. The framework decides what each beat does; the moves decide how it is said. Never reorder a repost's points.

| # | Move | Do | Never |
|---|---|---|---|
| 1 | Open on a lived moment or news | A full scene in one breath, said to "you" (the inbox you can't keep up with) or news with who it hits | open with a definition or a rule |
| 2 | Turn in line two | "but…", "here's the problem" | let line two just add detail |
| 3 | One hold line | ask the viewer to stay, or point at the best part ("stay for the third one, that's the one that brings enquiries") | more than one |
| 4 | Carry with consequence words | each line picks up the last one's result: so, because, that means, which is why, but here's the catch, turns out; once a reel ask the viewer's own question and answer it | place points side by side ("the top is… the middle is…"), or join beats with "and then" (a beat you can only join with "and then" has no tension: rewrite it so the link is "but" or "so/therefore") |
| 5 | Every point is a small scene | what happens in someone's day, plus one vivid detail; in a list, a re-hook between items | define a term as the point |
| 6 | Explain with what they already touch | an Excel sheet, a phone, the shop counter; local places and examples from the ICP file | a comparison from another country's life |
| 7 | The product walks in as the fix | after the pain: "so we gave this job to…" (the brand's own voice from its content strategy), one test or moment with its result, then the ease said as what they no longer do ("you just check it and post") | a line about a document, a plan or a feature list |
| 8 | Reframe, then one ask | a takeaway that turns the story ("it was never the posting, it was the mix"), then one ask with a named kind of person ("share this with a friend who posts every week") | two asks |
| 9 | (Tamil Nadu ICP) a Tamil-life scene first | 4-10 s everyone knows (relatives asking about the wedding, fixing amma's phone, a film line), then "and this is actually…" | a scene from a Do-Not-Target group |
| 10 | (Tamil Nadu ICP) one running comparison | one shared picture carries the whole reel (Doraemon and Nobita for an AI agent) | three different comparisons |
| 11 | Headache → fix | name the pain as their headache, then "for exactly this…"; with two options, "if yours is X, use this" | a fix before the headache |

**Spoken texture:** keep small joining words: just, actually, so, now, basically, which, you. Never trim them to hit a length (owner 2026-11-30: a reel may run to 40 s rather than lose them).

**Read-aloud test (QA gate and verifier):** name each move the script uses. A reel script must use 1, 4, 5 and 7 (and 8's single ask); missing any of these is a C1 fail at 2 or below.

**"And then" check** *(added 2026-12-06, from the storytelling skill in artemnovitckii/content-skills, MIT; idea only)*: list the joins between beats. Each join should be "but" or "so/therefore" (or move 4's consequence words). Quote every join that is only "and then" or a plain list. A numbered list ("number one, number two") is judged by move 5 instead: each item needs its own small re-hook; the ordinal word alone is not a join, so flag a list that has none, once, not once per item. The literal words "and then" between beats are already a code fail (`formats_check.py copy`, `formats.json` `banned_transition`); this check is about the idea, any join that is only a plain list. **Note only for now, not a fail**: it becomes a C1 fail after it has been tried on three real scripts and flagged the right lines. English scripts; for Tamil and Tanglish judge by meaning, not the word.

## Tamil and Tanglish scripts

*Owner, 2026-12-05: Tamil scripts learn from Tamil speakers, not from the English shape.* Flow from six long Tamil videos (Karka Kasadara counted double for carry and storytelling, Social Eagle, AI Coach John, The AI Dude, AI with Thiru; the 79-minute tutorial counted down); speed, length and the check limits from the 43 Tamil reels of the 2026-12-01 study (@the_ai_dude, @iswaryaagp, @baskaranbuilds.tamil). Evidence with timestamps: `<client>/02-content-plan/_research/sentence-style/tamil-speakers/tamil-flow-study-2026-12-05.md` in the Eligoo workspace.

**Why separate numbers:** Tamil glues words together ("எடுக்கிறதுக்கு" = "for taking"), so one Tamil word often carries two or three English ones. Count words as written in the script; an English word with a Tamil ending ("video-ல", "setup-க்கு") is one word.

### Shape and sound (replace English rules 1, 2, 3, 4, 11 and 12)

| # | Rule | Measured |
|---|---|---|
| T1 | **About 8 words a sentence, one thought.** In ten sentences: 2-3 short (5 or fewer), 4-5 medium (6-10), about 2 longer (11-15), at most 1 over 15. | middle sentence 7-9 in all six speakers and the reels |
| T2 | **A breath every 5-6 words.** A comma or a verb join (பண்ணிட்டு, -னா, -உம்) between pieces; never pieces under 3 words in a row. | words between commas: middle 6 in reels, never under 3.5 |
| T3 | **35-45% English words.** Tool, business and tech nouns in English with a Tamil ending; verbs as English + பண்ணு / ஆகு ("build பண்ணுங்க", "miss ஆகுது"). Feelings, the story and the joining words stay Tamil. | reels 44% (29-69%); Karka's life talk 10% |
| T4 | **Join the Tamil way.** About 1 sentence in 5 opens with அப்ப, ஆனா, So, ஏன்னா, அடுத்து or இப்ப. Never open with "And": Tamil joins inside the sentence. | 13-30% of sentences |
| T5 | **1 or 2 questions a reel, each answered in the very next line.** "...என்ன தெரியுமா?" ("do you know what...?") then the answer holds the listener for one breath. Also say the viewer's own question for them ("இப்ப உடனே ஒரு கேள்வி வரும்...") and answer it. | 6-11% of sentences are questions, 62-100% answered at once |
| T6 | **Spoken endings only:** இருக்கு, இருக்கும், கிடையாது, இல்ல, முடியும், போதும், பண்ணுங்க. Never written Tamil (இருக்கிறது, ஆகும், செய்யவும்). Asks end in -ங்க. | top last words in all six |
| T7 | **Speed about 170 words a minute** on the finished voice, counted as in T1. A 40 s reel holds about 113 words. Transcribe the final mix to check the brand name and key words are clear. | reels 170 (168-174 per creator); long videos 143-168 |
| T8 | **Pause at each full stop, about 0.4 s;** commas short. | 70-96% of pauses fall at a sentence end, middle 0.36-0.56 s |

**Small words:** keep தான் (it is *this*), just, actually, simple-ஆ. "வந்து" (a filler, like "um") at most once a reel: the two best speakers almost never use it. No "Okay-வா?" / "சரியா?" check-ins in a reel. No subscribe or bell request: a reel has one ask, at the end.

### Tamil moves (with the speaker moves above)

| # | Move | Example (from the study) |
|---|---|---|
| TA | **Open with a big claim about the viewer's own life, turn it by line 2 or 3** | "உங்க வாழ்க்கையோட தரம் ஒரே ஒரு விஷயத்தை பொறுத்து மட்டும்தான் அமையுது." / "...அப்படின்னு நினைக்கிறீங்களா? அதுதான் நிறைய பேர் பண்ற biggest mistake." |
| TB | **Question turn** (T5): the main way to carry a Tamil listener, once a reel | "நம்ம ஏன் பல நேரத்துல தவறான முடிவு எடுக்கிறோம் தெரியுமா?" then the answer |
| TC | **"Not X, it's Y" contrast** with இல்ல / கிடையாது and தான். Use it to reframe, mid-reel or at the end | "இங்க problem lead இல்ல, problem follow-up." / "clients AI-க்கு money கொடுக்க மாட்டாங்க. ஆனா missed appointments-அ reduce பண்ண money கொடுப்பாங்க." |
| TD | **Numbered points: short label, then a scene.** Label in 3-4 words ("முதல் காரணம் emotion."), then one moment from shared life (cricket, a TV laugh track, a dental clinic's missed enquiries). A label with no scene is a list: fail. | Karka 03:57-04:47 |
| TE | **One-line truth signpost** before the key line | "ஒரே line-ல சொல்லணும்னா...", "சிம்பிளா சொல்லணும்னா...", "இங்க ஒரு உண்மையை சொல்லணும்னா..." |
| TF | **நம்ம for the problem, நீங்க for the ask.** The problem is shared, never a lecture; the action belongs to the viewer. | "நம்ம எல்லாருக்குமே போதுமான அறிவு இருக்கு." then "...நீங்க உருவாக்குங்க." |
| TG | **Close by echoing the opening line, then one ask that names who it is for or asks for one word** | "business opportunity தேடுற ஒவ்வொருத்தருக்கும் இத share பண்ணுங்க" / "comment-ல ஒரு one word-ல type பண்ணுங்க" |

Moves 9-11 (Tamil-life scene first, one running comparison, headache to fix) still apply to Tamil Nadu brands. For a Tamil script the read-aloud test also names TB or TC: a Tamil reel with neither is a C1 fail at 2 or below.

**The check** (`formats_check.py copy`) switches to `formats.json` → `script.tamil` when a reel's hook or script has Tamil letters: middle sentence 6-11 words, at most 1 in 5 over 15, pieces between commas 3 words or more, English 25-65%, spoken hook 16 words at most, 170 words a minute for the length. These are a safety net: 34 of the 43 Tamil reels pass them all (English: 41 of 51).

## Hooks

| Hook | Limit |
|---|---|
| Spoken first line of a reel (`hook`, `script_beats.hook`) | One complete sentence, about 12 to 18 words, 20 at most: who, what happened, why care |
| Same, Tamil or Tanglish | One complete sentence, about 8 to 12 words, 16 at most (Tamil reels: middle 10) |
| Hook on screen (`hook_on_screen`, cover, labels) | 8 words at most (a storyboard may ask for 3 to 5) |
| Carousel, poster and story `hook` | 8 words at most |

## Test before approving a script

Read it aloud as if to someone who has never heard of the tool. After each sentence, can they say what it meant in their own words? If not, add the explanation or cut the name.

## Shape example (made up; check claims against the brand files)

Choppy: "Missed follow-ups? Meet your fix. One chat. One reminder. Done."

Right: "If you forget to follow up on payments, here's a small fix you can set up in one chat. You tell Claude who owes you and by when, and it writes the reminder for you. But it does not send anything, so you read it first and then you say yes."
