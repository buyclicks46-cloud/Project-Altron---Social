# Altron Social

51 Hermes skills that run a brand's organic Instagram: brand foundation, monthly content plan, posters, carousels, reels and stories, editing, sound, quality checks and publishing.

## Install
Tell your Hermes agent:

> Clone this repo and follow `HERMES-TASK.md`.

Hermes downloads the repo, loads the skills, installs the programs they need, runs free checks and writes `HERMES-REPORT.md`. It spends no money and posts nothing.

Do not install with `hermes skills tap add` or `hermes skills install`: those copy only part of each skill, and these skills need the whole repo.

## What is inside
| Folder | What it is |
|---|---|
| `skills/` | the 51 skills (start with `conductor`, name `altron-agent`) |
| `agents/` | 5 checker agents the skills call |
| `requirements/` | Python package lists |
| `Master Assets/` | shared sound effects and fonts (about 1.2 GB) |
| `docs/` | test cases the quality gate reads |

## After setup
Add your own API keys (fal, Apify, Sarvam, ElevenLabs, OpenAI and the rest) by hand in each brand's `_system/.env`. Then ask Hermes to run `altron-agent` for your brand.
