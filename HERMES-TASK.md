# Hermes task: set up Project Altron - Social

You are Hermes. This file is your whole task. Read it top to bottom before you do anything.

## The picture
This repo is a new shop, fully stocked: the skills (recipes), the shared sound and font stock, and the checker agents. Your job is to:
1. Download the shop and put it where you can use the skills.
2. Install the machines and tools they need (they are not in the repo on purpose).
3. Prove the shop works with free checks.
4. Write a report.

You do not serve customers yet: no client work, no paid calls, no posting.

## Words used here
- **The shop** = your downloaded copy of this repo (the folder this file is in).
- **The user** = the person who asked you to set this up.

## Hard rules
1. **Install with `git clone` only.** Do not use `hermes skills tap add` or `hermes skills install` for this repo: they copy only `SKILL.md` and a few folders, and these skills also need their `engine` folders, `Master Assets` and each other.
2. **Keep the layout.** `skills`, `Master Assets` and `docs` must stay side by side in the shop. Scripts find each other and the shared stock by walking up the folders. If you split them, sounds, fonts and the key finder stop working.
3. **No money, no posting.** Run no paid AI call, no render, no voice generation and no Instagram post. Free checks only. If a step seems to need money, stop and ask the user.
4. **No keys.** Do not create, read or copy any `.env` file or API key. The user adds keys by hand later. A check that fails only because a key is missing counts as expected, not as a fault.
5. **Do not edit skills** to make a check pass. Write the problem in your report instead. The one exception is the settings in step 4.
6. **Stop and ask** when something here does not match what you find, for example a folder missing or a version that cannot be installed.

## Step 1: Know what is in the shop
| Item | What it is |
|---|---|
| `skills\` | 51 skills, one folder each (`skills\<name>\SKILL.md`): the conductor (`skills\conductor`, name `altron-agent`), brand foundation, content plan, design, render, edit, sound, quality checks, publish |
| `agents\` | 5 checker agents (content-verifier, foundation-checker, plan-checker, visual-checker, skill-eval-judge) |
| `requirements\` | exact Python package lists for step 3 |
| `Master Assets\Edit Assets\` | built-in sound effects (1,085 files) and their database, shared by all brands (1.1 GB) |
| `Master Assets\Font Assets\` | font library and font index (147 MB) |
| `docs\evals\` | test cases the golden gate reads while it runs (keep it) |

No client data is in the shop. Each brand's files live in that brand's own folder, which the user gives later.

## Step 2: Download the shop and load the skills
1. Clone the repo to `~/.hermes/altron/altron-social` (outside `~/.hermes/skills`):
   `git clone <repo address the user gave you> ~/.hermes/altron/altron-social`
2. Add the shop's `skills` folder to `skills.external_dirs` in `~/.hermes/config.yaml` (keep any lines already there):
   ```yaml
   skills:
     external_dirs:
       - "~/.hermes/altron/altron-social/skills"
   ```
   Do not move the skills into `~/.hermes/skills`: `Master Assets` must stay next to `skills`.
   If you cannot load skills this way, stop and tell the user.
3. Confirm you can see the skills: list them and count them. Expect 51 skills, or 58 if you also count the 7 sub-skills inside `skills\brand-edit\skills\` (58 `SKILL.md` files in total). If you do not list those 7, say so in the report; brand-edit can still use them by reading their files.
4. **Checker agents:** put the 5 files from `agents\` where you keep sub-agents or delegate instructions. If you have no such place, leave them where they are and say so in the report. Skills call these checkers by name.

## Step 3: Install the machines and tools (download)
Before installing anything, check whether it is already there. Do not install twice.
Downloads are free, but if any installer asks for a paid licence or an account, stop and ask the user.
Versions were read from the author's PC on 2026-12-10. Match them where you can.

### 3A. Programs
| Program | Version | Used by | Check |
|---|---|---|---|
| Python | 3.10.11 (keep 3.10) | every skill with a script | `python --version` |
| ffmpeg + ffprobe | 9.0.1 | 20+ skills: every render, edit, sound and check step | `ffmpeg -version` |
| uv | 0.12.12 | builds the Python setups; brand-edit, brand-sound-effect, harness-layer, routine-runner | `uv --version` |
| Node.js + npm/npx | 26.0.0 | brand-edit (Remotion, hyperframes), brand-dashboard | `node --version` |
| yt-dlp | 2026.12.12 or newer | fastlane, video-style, content-strategy, scrape-provider | `yt-dlp --version` |
| git | any | cloning this repo and the repos in 3D | `git --version` |
| Composio CLI | latest | ig-fb-publish backup route, harness-layer | `composio --version` |
| Playwright Chromium | latest | brand-visual, brand-dashboard, brand-edit | `npx playwright install chromium` |

### 3B. Python setups (build fresh from the package lists)
`~` below means the home folder of the user Hermes runs as (on Windows `C:\Users\<name>`). The skills look in exactly these places.
For each row: `uv venv <folder> --python 3.10`, then `uv pip install --python <folder> -r requirements/<list>`.
The main Python has no setup: `python -m pip install -r requirements/requirements-main-python.txt`.

| Setup folder | Package list | Used by |
|---|---|---|
| main Python | `requirements-main-python.txt` | many skills |
| `~/.claude-video-skills-data/soundeffects-venv` | `requirements-soundeffects.txt` | brand-sound-effect, routine-runner |
| `~/.claude-video-skills-data/leadgenman-produce-venv` | `requirements-leadgenman-produce.txt` | brand-edit produce |
| `~/.claude-video-skills-data/ocr-venv` | `requirements-ocr.txt` | content-qa-gate, harness-layer, routine-runner, product-shoot, fastlane |
| `~/.claude-video-skills-data/demucs-venv` | `requirements-demucs.txt` | video-style, edit-asset-intelligence |
| `~/.claude-vision-data/venv` | `requirements-vision.txt` | brand-visual, edit-asset-intelligence, brand-sound-effect |
| `~/.claude-video-skills-data/earshot/.venv` (inside the earshot repo, 3D) | `requirements-earshot.txt` (its line `-e git+...earshot` means earshot itself: run `uv pip install -e ".[listen]"` inside the repo instead) | brand-sound-effect, video-style |

### 3C. AI models
They download themselves on first use. Fetch them now only if the user says so (about 5 GB in total).
| Model | Used by | Where it is stored |
|---|---|---|
| Whisper base, small, small.en, medium | fastlane, video-style, edit-asset-intelligence, brand-sound-effect, brand-edit | `~/.cache/whisper/` |
| faster-whisper small, HTDemucs | brand-edit produce, video-style, edit-asset-intelligence | `~/.cache/huggingface/` |
| CLIP vit-base-patch32, CLAP htsat-unfused | brand-visual, edit-asset-intelligence, brand-sound-effect | `~/.claude-vision-data/hf/` |
| U2Net human-seg | brand-edit (cut a person out) | `~/.u2net/` |
| LAION larger-CLAP, MIT AST AudioSet | earshot | `~/.claude-video-skills-data/earshot/.cache/hf/` |
| RapidOCR | content-qa-gate, harness-layer, product-shoot | comes with its Python package |

### 3D. GitHub repos (workshop tools)
| Repo | Need | Used by | Clone command |
|---|---|---|---|
| github.com/Leonxlnx/earshot | needed | brand-sound-effect, video-style, edit-asset-intelligence (listening check) | `git clone https://github.com/Leonxlnx/earshot ~/.claude-video-skills-data/earshot` |
| github.com/google/fonts | needed (about 3 GB): brand-visual copies each brand's chosen font files from it | brand-visual | `git clone --depth 1 https://github.com/google/fonts ~/.claude-video-skills-data/google-fonts` |
| hyperframes | no clone: brand-edit pro-edit runs it with `npx hyperframes` | brand-edit pro-edit | none |

A different place works too: set `EARSHOT_PY` (the earshot `.venv` Python) or `GOOGLE_FONTS_REPO` (the fonts folder) and say so in the report.

### 3E. Node packages
- Run `npm install` in `skills/brand-edit/engine/premium/remotion-template/` (Remotion).
- brand-dashboard: skip for now. Its `build_dashboard.py --setup` installs its own packages when a dashboard is first built.

## Step 4: Write the settings
Only one thing needs changing: the sound database.
- `Master Assets/Edit Assets/_system/edit_assets.db` stores 1,263 full file addresses (1,079 in table `assets`, 184 in table `audio_earshot`) that start with `<stored>` = `D:\DIGITAL MARKETING\R&D\Claude cowork\Hermes\Project Altron - Social` (the folder on the author's PC). `<shop>` = the shop's full address. Keep a copy as `edit_assets.db.bak`, then run this one line from the shop root (on Mac/Linux it also turns `\` into `/`):
  `python -c "import os,sqlite3,sys; c=sqlite3.connect(sys.argv[1]); o,n=sys.argv[2],sys.argv[3]; [c.execute(f'update {t} set path=replace(replace(path,?,?),?,?)',(o,n,chr(92),os.sep)) for t in ('assets','audio_earshot')]; c.commit(); print('left:',[c.execute(f'select count(*) from {t} where path like ?',(o+'%',)).fetchone()[0] for t in ('assets','audio_earshot')])" "Master Assets/Edit Assets/_system/edit_assets.db" "<stored>" "<shop>"`
  Expected output: `left: [0, 0]`.
- Nothing else: `skills/edit-asset-intelligence/edit_config.json` already uses addresses relative to the shop and to `~`.
- If `~/.claude-video-skills-data/assets-root.txt` already exists, brand-edit reads its library from the folder written there instead of the shop. Do not change it (another program may use it); name it in the report.
- If a Python setup, model or repo cannot be put where step 3 says, do not edit the skills. List each one in the report; the user decides.
- **Old addresses in the instructions:** a few texts still name old folders (`0 Pillars`, `1 Booster Phase 1 - Organic Social`, `D:\...`) as history. Every skill now sits in `skills/`. Never set any setting to such an old address.

## Step 5: Prove it works (free checks, run from the shop root)
First set `PYTHONIOENCODING` = `utf-8`: some scripts print Tamil letters, which a non-UTF-8 terminal cannot show.
Run each check exactly. Write the real output line in the report next to the expected result.

| # | Check | Command | Expected |
|---|---|---|---|
| 1 | Machines installed | `python skills\brand-connect\scripts\tools_check.py --tier all` | TOOLS READY |
| 2 | All Python files load | `python -m compileall -q skills` | no errors (177 files) |
| 3 | Sound picker | in `skills\brand-sound-effect\engine`: first set `UV_PROJECT_ENVIRONMENT` = the full address of `~/.claude-video-skills-data/soundeffects-venv`, then `uv run python doctor.py` | READY, 952 pickable sounds |
| 4 | Reel editor | in `skills\brand-edit\engine`: first set `UV_PROJECT_ENVIRONMENT` = the full address of `~/.claude-video-skills-data/leadgenman-produce-venv`, then `uv run python doctor.py` | READY (warnings about missing keys are expected) |
| 5 | Asset library | `python skills\edit-asset-intelligence\scripts\doctor.py` | 23 pass, 0 fail (warnings are fine) |
| 6 | Golden gate | `python skills\harness-layer\scripts\golden_gate.py check brand-dna` | brand-dna CLEARED |
| 7 | Health alarm | make an empty test folder with an empty `_system` folder inside it, then `python skills\harness-layer\scripts\doctor.py <test folder> --plant-test` | ALARM TEST: PASS |
| 8 | Conductor | make an empty test folder, then `python skills\conductor\scripts\pipeline_status.py --workspace <test folder>` | lists Brand Foundation with brand-connect and brand-onboarding-ig as ready; warnings about missing keys are expected |

Run scripts as `python <script>`, not `python -I`: isolated mode stops a script from finding its neighbour files.
Never run `uv run` or `uv sync` inside the shop without setting `UV_PROJECT_ENVIRONMENT` first: otherwise uv builds a large Python setup (about 700 MB) inside the skill folder.
**Known old faults (do not try to fix them):** `skills\content-qa-gate\scripts\measure_video.py` self-test fails, and content-writer names 3 reference files that do not exist.

## Step 6: Report
Write `HERMES-REPORT.md` in the shop root, in plain words for a non-programmer:
1. **Where the shop is:** the shop's address, the `external_dirs` line you added, and the skill count you saw (51 or 58).
2. **Installed:** one line per program, setup, repo and package: installed now / was already there / failed (with the error).
3. **Settings written:** each file and what changed.
4. **Checks:** the table from step 5 with the real result next to the expected one: PASS / FAIL / EXPECTED (missing key).
5. **Problems:** each one with what you saw, what you think caused it, and what the user must decide.
6. **Not done:** anything skipped and why.

Then tell the user in one or two lines: "The shop is ready" or "The shop is not ready: <the main reason>".

## Not your job (now)
- Adding keys (`.env`): the user.
- Running a skill for a real brand, rendering, voice, posting: later, with the user's yes.
- Other phases (Meta Ads, LinkedIn, Search, Outbound), Toolbox and Builders: not in this shop yet.
