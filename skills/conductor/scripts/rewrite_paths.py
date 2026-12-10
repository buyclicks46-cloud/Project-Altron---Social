"""Rewrite old client-workspace paths in skill text to the layout in references/client-layout.json.

    python rewrite_paths.py <skills-root> [--apply]     # default is a dry run that prints counts per file

Text files only (.md .json .html .txt). Safe to run twice: a path already inside its folder is left alone.
Python scripts are NOT touched; their paths are built in code and are edited by hand.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
L = json.load(open(os.path.join(HERE, "..", "references", "client-layout.json"), encoding="utf8"))
STEMS = "|".join(sorted(map(re.escape, L["files"]), key=len, reverse=True))
KINDS = "|".join(L["creative_kinds"])
SLUG = r"\{((?:brand_)?slug)\}"
END = r"(?=\.(?:md|json|html|gs|jsonl)\b|[\s`'\")\]*,;:|]|$)"


def where(stem):
    return L["files"][stem]


RULES = [
    # {slug}_brain/{slug}-<stem>  ->  <folder>/{slug}-<stem>
    (re.compile(SLUG + r"_brain/\{\1\}-(" + STEMS + r")" + END),
     lambda m: "%s/{%s}-%s" % (where(m.group(2)), m.group(1), m.group(2))),
    (re.compile(r"\{slug\}_brain/\{(employee|target_employee)\}-insights-log"),
     lambda m: "_system/logs/{%s}-insights-log" % m.group(1)),
    (re.compile(SLUG + r"_brain/logo\b"), lambda m: "00-client-files/logo"),
    (re.compile(SLUG + r"_brain/style-references\b"), lambda m: "01-brand/style-references"),
    # {slug}-<stem> at the workspace root  ->  <folder>/{slug}-<stem>
    (re.compile(r"(?<![\w/\-.])" + SLUG + r"-(" + STEMS + r")" + END),
     lambda m: "%s/{%s}-%s" % (where(m.group(2)), m.group(1), m.group(2))),
    # workspace configs
    (re.compile(r"(?<![\w/\-.])(scrape-provider\.json|render-provider\.json|routine\.json)"),
     lambda m: "%s/%s" % (L["workspace_files"][m.group(1)], m.group(1))),
    # outputs/ split by kind
    (re.compile(r"outputs/prompts/poster_"), lambda m: "03-creatives/poster/poster_"),
    (re.compile(r"outputs/prompts/?"), lambda m: "03-creatives/poster/"),
    (re.compile(r"outputs/(" + KINDS + r")_"), lambda m: "03-creatives/%s/%s_" % (m.group(1), m.group(1))),
    (re.compile(r"outputs/\{(kind|type)\}_"), lambda m: "03-creatives/{%s}/{%s}_" % (m.group(1), m.group(1))),
    (re.compile(r"outputs/\{stem\}"), lambda m: "03-creatives/{kind}/{stem}"),
    (re.compile(r"outputs/(render|REVIEW|edit|produce)\b"),
     lambda m: L["folders_moved"]["outputs/" + m.group(1)]),
    # whole folders
    (re.compile(r"(?<![\w/\-{}])style-references(?![\w\-])"), lambda m: "01-brand/style-references"),
    (re.compile(r"(?<![\w/\-])scrape/(?=\{job\}|`|\s|$)"), lambda m: "_system/scrape/"),
]

SKIP_DIRS = {"__pycache__", ".git", "extracted", "node_modules", "fonts", "skill-live-tester"}
SKIP_FILES = {"skill-brief.md", "pipeline-map.json", "client-layout.json", "LANES.md", "README.md",
              "booster-nova-eligoo-research.md"}


def rewrite(text):
    n = 0
    for rx, fn in RULES:
        text, k = rx.subn(fn, text)
        n += k
    return text, n


def main():
    root = sys.argv[1]
    apply = "--apply" in sys.argv
    total = files = 0
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for name in fn:
            if not name.endswith((".md", ".json", ".html", ".txt")) or ".bak" in name or name in SKIP_FILES:
                continue
            p = os.path.join(dp, name)
            try:
                t = open(p, encoding="utf8", newline="").read()
            except (UnicodeDecodeError, OSError):
                continue
            new, n = rewrite(t)
            if n:
                files += 1
                total += n
                print("%4d  %s" % (n, os.path.relpath(p, root)))
                if apply:
                    open(p, "w", encoding="utf8", newline="").write(new)
    print("\n%s: %d replacements in %d files" % ("APPLIED" if apply else "DRY RUN", total, files))


if __name__ == "__main__":
    main()
