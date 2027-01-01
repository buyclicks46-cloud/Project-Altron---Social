# Check sheet: brand-onboarding-ig

**Files on the slip:** `01-brand/{slug}-onboarding-intake.json`, `01-brand/{slug}-channel-audit.md`
**Sources:** the owner's own words: `business_input.raw_input` and the owner's answers inside the intake; `00-client-files/` (text files and price lists). Competitor and Instagram numbers come from the profile read recorded in the intake. There is no earlier file to compare with, so the two files are also compared with each other.

A script already tested that the files open and the fields exist. You test what is in them.

1. **Every required answer is really there** (not `null`, not `""`, not an empty list): location; target market scope and countries; customers per month; average order value; repeat business; subscription yes or no; the Instagram handle or "none" and its current state; the goal, and its type; the brand voice: at least one energy (`core_energy`) with its style refinement (`style_layer`; a third or fourth energy has none); at least one customer segment and one offer. Asked only since a date, so required only in files dated on or after it: `audio.voice_route` (2026-11-19), reel language and the research budget (2026-11-26), must-see-the-real-thing (2026-11-28), monthly capacity (2027-01-01; `null` is right when the client was not sure). A goal number or a deadline may be `null` only when the owner gave none.
2. **The goal is the owner's goal.** Type, metric, number and months in the split fields say the same as the owner's own sentence (`primary_goal`, `goal_detail`). A current number is not used as a target.
3. **Business facts come from the owner.** Products, prices, places, hours, years, numbers of staff or customers, and features in the audit stand in `raw_input`, the other answers or `00-client-files/`.
4. **Competitors are what was read.** Names, handles, follower counts and bios are the same in both files. 3 or more were named, or the file says why fewer. A profile that could not be read has no numbers, and the status then says so (`partial` or similar, never `complete`). Follower counts and bios are what a public profile shows; reach, engagement rate, sales or posting frequency given as read facts without a source are invented.
5. **The sums are right.** Lifetime value = average order x 2.5 (repeat A), x 1.5 (B) or x 1.1 (C). Customers per month, order value, lifetime value and the Instagram numbers are the same in both files.
6. **Customer groups** named in the audit and the handoff are the ones the owner picked or typed. A hypothesis says what it is based on, and that thing exists.
7. **Nothing was invented for what was not asked.** This step collects no ad budget, cost per lead, return or channel ranking: those fields are `null` or "Not collected", never a number and never 0.
