# Example videos: backup sources and the music box

*Read in Step 1, when the user has no videos at hand or pasted links in the music box. `W`, `S` and `V` mean the same as in SKILL.md.*

## Item 5 of the form: no videos at hand

5. **No videos at hand?** A backup under the two, for a user who has none: **A)** the competitor profiles already on file: reads `02-content-plan/_research/{slug}-reel-transcripts.json`, ranks by `outlier_multiple` (else `plays`), skips anything with no `postUrl`, top 10 to 20, at most 4 per profile, no new cost. **B)** paste 4 or 5 profiles (or one whose style the owner wants): list each with `python <scrape-provider>/scripts/scrape_job.py run social.instagram.reels '{"usernames": ["a", "b"], "results_limit": 30}' --workspace W` (Apify only lists the reels, a few cents; it writes `_system/scrape/social.instagram.reels/<time>.json` with each reel's `shortCode`, plays and likes), rank by plays, and write the links as `https://www.instagram.com/reel/<shortCode>/`; yt-dlp downloads them for free. The paid transcript route (`content-strategy/scripts/pull_reel_transcripts.py --purpose style`) is not used for style. **C)** go on without example videos: write `status: not_needed (the owner went on without example videos, {date})`, say that reels then use the skills' own defaults until videos come, and stop.

## The music box

**Music box** *(owner, 2026-12-03)*: the same form has one optional box, "Reels whose music you like: paste their links". Only links pasted there are used for music, never the style reels. After the form run `edit-asset-intelligence/scripts/reel_music.py` `set <links...> --workspace W` (sfx venv): it takes each reel's music as it is into the brand's own music set and writes `01-brand/{slug}-music-set.html`, where the owner can hear each one. Posts then pick from this set first. Empty box: nothing is taken. The owner can send more links any time, and this one command is the whole step.
