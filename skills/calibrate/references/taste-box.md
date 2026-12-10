# The "anything to change?" box

*(Owner, 2026-12-08. Plan: `docs/taste-loop-plan.md`.)* Used wherever a finished post is approved. It is one optional line on the approval that is already being asked, never an extra stop:

> **Anything to change?** (leave empty if not)

Empty, silence or only a yes: save nothing.

## Sort what they say

`W` = the brand's folder. `T` = `<skills>/calibrate/scripts/taste.py`. Each separate point is sorted on its own. First run `python T list W`.

| What they said | Kind | Do |
|---|---|---|
| About this one post ("swap this photo", "fix this date") | this post only | Fix the post. Save nothing. |
| How they like it: size, spacing, colour, pace, tone, voice, sound ("logo is too big") | taste | `python T add W --area {areas} --text "{preference}" --post {post_id} --words "{their words}"` |
| The same wish as a live entry in the list, in any words | taste, repeated | `python T again W T-00N --post {post_id} --words "..."` (it becomes fixed) |
| Taste with "always" or "from now on" | fixed taste | `add` with `--always` |
| A must or never that anyone can check by looking ("never write a price", "never put the logo on the photo"), **from the brand owner or the operator** | rule | `python T rule W --area {areas} --text "{rule}" --post {post_id} --words "..."` Checkers enforce it from now on. |
| "Remove T-00N", "forget that" | remove | `python T remove W T-00N --why "..."` |

- **Unsure between taste and rule: taste.** A client who is not the brand owner can only add taste.
- `{areas}` (comma list): `poster carousel reel story script caption hook cover voice sound motion topics all`. Name every format the wish plainly covers: "logo too big" on a poster is `poster`; "logo too big everywhere" is `all`.
- Write the preference so it works on the next post ("Keep the logo about 15% of the width"), not about this one ("make it smaller"). Put a number in when the post gives one to compare with.
- A number rule about how a reel moves ("no shot over 2 seconds") needs a measuring line: save it as taste (`motion`) and say `/calibrate` can make it a measured rule.
- One brand only. Never write it into another brand's file or into brand-dna.

## Then

1. Say in one line what was saved: *"Saved as taste T-003 (poster): keep the logo small. Say 'remove T-003' to undo."*
2. If they asked to change this post, fix it as the calling skill describes; a changed file needs a new approval. A yes with a remark for next time stays a yes: remake nothing.
