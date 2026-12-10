# Skill Brief — Brand DNA

## Source
- Instructions file: `D:\DIGITAL MARKETING\R&D\Claude cowork\skills\brand-dna\SKILL.md`
- Knowledge Base file: None (all reference material is inline in SKILL.md)
- Conversion date: 2026-06-29

## 1. Name & Trigger

```
name: brand-dna
triggers:
  - "build my brand DNA"
  - "create brand context"
  - "define my brand voice and ICP"
  - "I need a brand DNA file"
  - "set up my brand identity"
  - "who is my ideal customer"
  - "define my brand positioning"
  - "build brand profile for copy"
  - "/brand-dna"
anti-triggers:
  - "design my logo" (visual identity → brand-visual)
  - "create a content calendar" (strategy → brand-strategy)
  - "extract brand colors from my logo" (visual extraction → brand-visual)
  - "write me a caption" (copy production → caption writer, which consumes brand-dna output)
  - "build my brand guidelines" (visual guidelines → brand-visual)
description_draft: "Build a brand's complete context — ICP, voice register, differentiators, positioning statement, and counter-voice — from business info and user inputs. Produces a single brand DNA markdown file that all copy-producing skills consume (caption writers, hook generators, script writers, SMM). Run once per brand. Accepts website URLs, uploaded files, or plain text descriptions as input."
```

## 2. Workflow Breakdown

```
workflow:
  - step: 1
    name: "Collect plain-text inputs"
    type: output
    silent: false
    input: "None (skill initiates)"
    output: "User provides: business description source (URL / file / text), brand name, optional extras (founder, email, handles, location)"
    rules:
      - "Ask all questions in a single plain-text message"
      - "Do NOT use AskUserQuestion for this phase — requires free-text input"
    depends_on: []

  - step: 2
    name: "Process business description source"
    type: analysis
    silent: true
    input: "Business description source from Step 1 (URL, file, or text)"
    output: "Extracted business context: what the business does, who it serves, problems solved, products/services, pricing"
    rules:
      - "URL → WebFetch, extract structured info"
      - "PDF/image/brochure → Read tool, extract same info"
      - "Plain text → use as-is"
      - "Multiple inputs → cross-reference, URL is primary"
    depends_on: [1]

  - step: 3
    name: "Detect business category"
    type: conditional
    silent: true
    input: "Extracted business context from Step 2"
    output: "One of 6 categories: Product-based Brand, Service/Consulting, Wellness/Lifestyle, B2B/SaaS, E-commerce/Retail, Education/EdTech"
    rules:
      - "Match against detection signal keywords per category"
      - "If ambiguous → default to Service / Consulting"
    depends_on: [2]

  - step: 4
    name: "Auto-derive customer & offer options"
    type: analysis
    silent: true
    input: "Extracted business context from Step 2"
    output: "3 customer persona options, 3 offer options — all specific and grounded in actual business info"
    rules:
      - "Each option must be specific and grounded — never generic"
      - "Persona format: role, age range, city/region, need"
      - "Offer format: product/service name + approximate price"
    depends_on: [2]

  - step: 5
    name: "Present customer & personality clicks (Phase 2)"
    type: output
    silent: false
    input: "Auto-derived personas and offers from Step 4"
    output: "User selections for: customer persona, main offer, lead source(s), brand personality traits"
    rules:
      - "Use AskUserQuestion with 4 questions in one dialog"
      - "Q1 (Your Customers): single-select from 3 auto-derived personas"
      - "Q2 (Your Offer): single-select from 3 auto-derived offers"
      - "Q3 (Lead Source): multi-select from 6 fixed options"
      - "Q4 (Brand Personality): multi-select from 7 fixed options"
    depends_on: [4]

  - step: 6
    name: "Auto-derive positioning options"
    type: analysis
    silent: true
    input: "Business context (Step 2) + category (Step 3) + Phase 2 answers (Step 5)"
    output: "3 differentiator sets (3 bullets each), 3 positioning statements, 4 counter-voice options"
    rules:
      - "Differentiators: derived from business description + category"
      - "Positioning: format 'We help [who] achieve [outcome] without [obstacle]'"
      - "Counter-voice: derived from category + brand personality answers"
    depends_on: [3, 5]

  - step: 7
    name: "Present positioning clicks (Phase 3)"
    type: output
    silent: false
    input: "Auto-derived positioning options from Step 6"
    output: "User selections for: edge/differentiators, positioning statement, counter-voice items"
    rules:
      - "Use AskUserQuestion with 3 questions in one dialog"
      - "Q5 (Your Edge): single-select from 3 differentiator sets"
      - "Q6 (Your Promise): single-select from 3 positioning statements"
      - "Q7 (Never Say): multi-select from 4 counter-voice options"
    depends_on: [6]

  - step: 8
    name: "Derive tone & voice rules"
    type: transform
    silent: true
    input: "Brand Personality selections (Step 5, Q4) + business category (Step 3)"
    output: "4–7 specific tone rules"
    rules:
      - "Cross-reference personality selections against tone-rule mapping table"
      - "Always add: Content mode = organic-only, Emoji count = zero"
    depends_on: [5, 3]

  - step: 9
    name: "Build ICP"
    type: transform
    silent: true
    input: "Phase 2 answers (Step 5) + Phase 3 answers (Step 7) + business context (Step 2)"
    output: "Complete ICP: snapshot, core profile table, pain points & motivation, buying triggers, channel & content behavior, do-not-target list"
    rules:
      - "User notes override selected auto-derived options"
      - "Lead source selection determines ICP focus area (social proof, urgency, evaluation, trust, pain, initiatives)"
      - "Build all 6 ICP sections"
    depends_on: [5, 7, 2]

  - step: 10
    name: "Write brand DNA file"
    type: output
    silent: false
    input: "All derived data: brand identity, business description, ICP, voice register, differentiators, positioning, counter-voice"
    output: "File written to {brand_slug}_brain/{brand_slug}-brand-dna.md"
    rules:
      - "brand_slug = brand name lowercased, spaces → hyphens"
      - "Follow exact markdown template structure from SKILL.md"
      - "Counter-voice must be expanded to 5 items"
      - "Include last-updated date"
    depends_on: [8, 9]

  - step: 11
    name: "Confirm to user"
    type: output
    silent: false
    input: "Completed brand DNA file"
    output: "Chat summary: file location, category, ICP snapshot, voice summary, differentiators, positioning, next steps"
    rules:
      - "Follow exact confirmation template"
      - "Include next-step recommendations: /brand-visual, /brand-strategy"
    depends_on: [10]
```

## 3. Tool & Connection Map

```
tools_required:
  - tool: Read
    purpose: "Read uploaded files (PDF, image, brochure, pitch deck) provided as business description source"
  - tool: Write
    purpose: "Write the final {brand_slug}-brand-dna.md file to {brand_slug}_brain/"
  - tool: WebFetch
    purpose: "Fetch and extract business info from user-provided website URLs"
  - tool: AskUserQuestion
    purpose: "Present Phase 2 (4 questions) and Phase 3 (3 questions) as click-based selection dialogs"

inputs:
  - type: "Business description source"
    format: "Website URL, PDF, image, brochure, pitch deck, or plain text"
    required: true
    source: "user provides"
  - type: "Brand name"
    format: "Plain text — exact public-facing name"
    required: true
    source: "user provides"
  - type: "Optional extras"
    format: "Plain text — founder name, email, social handles, location"
    required: false
    source: "user provides"
  - type: "Phase 2 selections"
    format: "AskUserQuestion responses — customer persona, offer, lead sources, brand personality"
    required: true
    source: "user provides via click dialog"
  - type: "Phase 3 selections"
    format: "AskUserQuestion responses — edge, promise, never-say"
    required: true
    source: "user provides via click dialog"

outputs:
  - type: "Brand DNA file"
    format: ".md"
    destination: "{brand_slug}_brain/{brand_slug}-brand-dna.md"

external_dependencies:
  - name: "None"
    replacement: "All processing is internal. No external APIs or model-specific features required."
```

## 4. Operational Flow

```
flow:
  happy_path:
    1. "Skill presents plain-text collection prompt (business source, brand name, optional extras)"
    2. "User provides business description (URL, file, or text), brand name, and any extras"
    3. "Skill processes business description: WebFetch for URLs, Read for files, or use text as-is"
    4. "Skill detects business category from extracted description"
    5. "Skill auto-derives 3 customer personas and 3 offer options from business context"
    6. "Skill presents Phase 2 dialog via AskUserQuestion: 4 questions (customers, offer, lead source, personality)"
    7. "User selects options (optionally adding notes to override)"
    8. "Skill auto-derives 3 differentiator sets, 3 positioning statements, 4 counter-voice options from business context + Phase 2 answers"
    9. "Skill presents Phase 3 dialog via AskUserQuestion: 3 questions (edge, promise, never say)"
    10. "User selects options (optionally adding notes to override)"
    11. "Skill derives 4–7 tone rules from brand personality + category"
    12. "Skill builds complete ICP from all confirmed inputs"
    13. "Skill writes {brand_slug}-brand-dna.md to {brand_slug}_brain/"
    14. "Skill confirms to user with summary and next steps"

  branch_points:
    - condition: "Input type for business description"
      path_a: "URL provided → WebFetch to extract business info"
      path_b: "File uploaded → Read tool to extract business info"
      path_c: "Plain text → use as-is"
      path_d: "Multiple inputs (URL + file) → cross-reference, URL is primary"
    - condition: "Business category ambiguous"
      path_a: "Clear signals match one category → assign that category"
      path_b: "Ambiguous signals → default to Service / Consulting"
    - condition: "User adds notes to auto-derived options"
      path_a: "No notes → use selected option as-is"
      path_b: "Notes provided → user notes override the selected option"
    - condition: "Brand DNA file already exists"
      path_a: "No existing file → full run from Step 1"
      path_b: "Existing file → ask what changed, re-run only affected sections"

  halt_conditions:
    - trigger: "No business info provided at all"
      message: "HALT. Ask user to provide at least a short business description."
      resume: "User provides business description in any format → resume from Step 1 processing"
    - trigger: "URL unreachable"
      message: "Ask user to upload PDF/brochure or type a description instead."
      resume: "User provides alternative input → resume from Step 1 processing"
    - trigger: "Uploaded file unreadable"
      message: "Ask user to re-upload or type a description instead."
      resume: "User provides alternative input → resume from Step 1 processing"

  continuation:
    protocol: "Not explicitly defined. If interrupted mid-flow, resume from the last completed step using any already-collected inputs."
```

## 5. Failure Modes

```
failure_modes:
  - id: F1
    category: input
    condition: "No business info provided — user skips or refuses business description"
    severity: critical
    action: "HALT. Ask user to provide at least a short business description. Cannot proceed without it."

  - id: F2
    category: input
    condition: "URL unreachable — website is down, blocked, or returns error"
    severity: warning
    action: "Ask user to upload PDF/brochure or type a description instead. Offer alternative input paths."

  - id: F3
    category: input
    condition: "Uploaded file unreadable — corrupt PDF, unsupported format, or empty file"
    severity: warning
    action: "Ask user to re-upload or type a description instead."

  - id: F4
    category: process
    condition: "Auto-derived options rejected — user notes override all selected options"
    severity: warning
    action: "Use the user's note as the primary input. Do not force auto-derived options."

  - id: F5
    category: process
    condition: "Business category detection ambiguous — signals match multiple categories"
    severity: warning
    action: "Default to Service / Consulting. Continue with the flow."

  - id: F6
    category: quality
    condition: "Auto-derived personas/offers are generic — not grounded in actual business info"
    severity: warning
    action: "Each option must be specific and grounded in the extracted business context. Re-derive if generic."

  - id: F7
    category: process
    condition: "Phase 2 questions presented without auto-derivation — skipping auto-derive step"
    severity: critical
    action: "Must auto-derive options from business context before presenting Phase 2. Never present empty or placeholder options."

  - id: F8
    category: process
    condition: "Phase 3 options not informed by Phase 2 answers — derivation ignores user's personality/customer selections"
    severity: critical
    action: "Phase 3 auto-derivation must incorporate Phase 2 answers (personality, customer, category). Re-derive if disconnected."

  - id: F9
    category: output
    condition: "Counter-voice not expanded to 5 items — user selects fewer from Phase 3"
    severity: warning
    action: "Expand counter-voice to 5 items in the output file, even if user selected fewer. Derive additional items from context."

  - id: F10
    category: output
    condition: "Tone rules include paid CTAs, FOMO, or emojis — violating always-on content rules"
    severity: critical
    action: "Content mode must be organic-only. Emoji count must be zero. These rules are non-negotiable regardless of brand personality."

  - id: F11
    category: quality
    condition: "ICP lead-source adaptation missing — buying triggers and channel behavior not tailored to selected lead sources"
    severity: warning
    action: "Cross-reference lead source selections with the Lead Source Adaptation table to focus ICP correctly."

  - id: F12
    category: boundary
    condition: "User asks for visual identity, content strategy, or copy production during brand-dna flow"
    severity: warning
    action: "Complete brand-dna first, then redirect: /brand-visual for visuals, /brand-strategy for strategy, copy skills for writing."

  - id: F13
    category: process
    condition: "Update flow: existing brand DNA overwritten without reading first"
    severity: critical
    action: "Must read existing file first, ask what changed, and only re-run affected sections. Preserve unchanged sections."
```

## 6. Output Specification

```
output_spec:
  primary:
    type: "file"
    format: ".md"
    naming: "{brand_slug}_brain/{brand_slug}-brand-dna.md"
    content: |
      Structured markdown with these sections in order:
      1. Brand Identity (table: name, tagline, founder, website, handles, email, location)
      2. Business Description (1–2 paragraphs + category + problems solved + target customer)
      3. ICP Snapshot (3–4 line buyer summary)
      4. Core Profile (table: persona, industry, company type, size, geography, buyer role, decision process, budget, sales cycle)
      5. Pain Points & Motivation (3 primary, 2 secondary, 2 motivations, 2 fears)
      6. Buying Triggers (3 triggers + lead source context note)
      7. Channel & Content Behavior (table: platforms, format preference, communication style, trust signals, objection pattern)
      8. Do-Not-Target (3 profiles with reasons)
      9. Voice Register (register label + 4–7 tone rules table + content mode + emoji count)
      10. Key Differentiators (3 sharpened bullets)
      11. Positioning Statement (format: "We help [who] achieve [outcome] without [obstacle]")
      12. Counter-Voice (5 items)
      13. Footer (last updated date + re-run note)

  secondary:
    type: "chat brief"
    content: |
      Confirmation message including:
      - File save location
      - Detected category
      - 1-line ICP snapshot
      - Voice register summary
      - 3 differentiator bullets (short)
      - 1-line positioning statement
      - Next steps: /brand-visual, /brand-strategy, copy agents now active

  forbidden:
    - "Paid CTAs, FOMO language, or 'limited time' phrases in voice rules"
    - "Emojis in any output (file or chat)"
    - "Generic or ungrounded auto-derived options"
    - "Internal processing steps visible to user (silent steps must remain silent)"
    - "AskUserQuestion used for Phase 1 (plain-text collection must be a regular message)"
```

## 7. Reference Material Plan

```
references:
  inline:
    - name: "Business category detection signals"
      size: "~12 lines"
      reason: "Small lookup table used every run during Step 3. 6 categories with detection keywords."

    - name: "Brand personality → tone rules mapping"
      size: "~14 lines"
      reason: "Small mapping table used every run during Step 8. 7 personality types to tone rules."

    - name: "Lead source → ICP focus mapping"
      size: "~12 lines"
      reason: "Small mapping table used every run during Step 9. 6 lead sources to ICP focus areas."

    - name: "Voice register always-on rules"
      size: "~4 lines"
      reason: "Two mandatory rules (organic-only content mode, zero emojis) applied every run."

    - name: "AskUserQuestion dialog structures (Phase 2 and Phase 3)"
      size: "~70 lines"
      reason: "Fixed option sets for Q3 (lead source, 6 options), Q4 (brand personality, 7 options), and dialog structure for all 7 questions. Used every run."

    - name: "Brand DNA output template"
      size: "~140 lines"
      reason: "Full markdown template for the output file. Used every run during Step 10."

    - name: "Confirmation message template"
      size: "~15 lines"
      reason: "Chat output template used every run during Step 11."

    - name: "Update protocol"
      size: "~12 lines"
      reason: "Branching logic for updating existing files. Used conditionally but small enough to inline."

    - name: "Failure conditions table"
      size: "~8 lines"
      reason: "Small table of halt/fallback conditions. Used every run for validation."

  bundled: []

  shared:
    - name: "Business category detection signals"
      used_by: ["brand-dna", "brand-strategy (potential)", "brand-visual (potential)"]
      location: "Currently inline in brand-dna SKILL.md. If other skills need the same categories, extract to a shared references file."
```

---

## Ready for skill-creator
This brief is ready to feed into the skill-creator pipeline.
Run: `/skill-creator` and point it to this brief + the source agent files.
