"""Headless check of a built dashboard: screenshots, console errors, sideways scroll.

    python shoot.py <dashboard.html> <out_dir>

Writes overview.png (the 2D default view, full page) and overview-dark.png (the other look), then opens the 3D office tab for desktop-day.png, desktop-select.png, desktop-night.png, phone.png. Exits 1 on any console error (blocked font loads are ignored)
or horizontal overflow. Uses Chromium with the software WebGL renderer; PLAYWRIGHT_BROWSERS_PATH defaults to the SEO data folder.
"""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(Path.home() / ".claude-seo-data" / "ms-playwright"))
from playwright.sync_api import sync_playwright  # noqa: E402

page_path, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
url = page_path.as_uri()
errors, report = [], {}
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])

    def watch(pg):
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" and "font" not in m.text.lower() else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))

    pg = b.new_page(viewport={"width": 1280, "height": 1000})
    watch(pg)
    pg.goto(url)
    pg.wait_for_timeout(1200)
    pg.screenshot(path=str(out / "overview.png"), full_page=True)
    report["desktop_scroll_width"] = pg.evaluate("document.documentElement.scrollWidth")
    pg.click("#theme")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(out / "overview-dark.png"), full_page=True)
    pg.click("#theme")
    pg.click("[data-view=office]")
    pg.wait_for_timeout(2500)
    pg.screenshot(path=str(out / "desktop-day.png"))
    chip = pg.locator("#chips button[data-id=gauge]")
    if chip.count():
        chip.click()
        pg.wait_for_timeout(2200)
    pg.screenshot(path=str(out / "desktop-select.png"))
    pg.click("#home")
    pg.click("#night")
    pg.wait_for_timeout(2500)
    pg.screenshot(path=str(out / "desktop-night.png"))
    ph = b.new_page(viewport={"width": 400, "height": 900})
    watch(ph)
    ph.goto(url)
    ph.wait_for_timeout(2500)
    ph.screenshot(path=str(out / "phone.png"), full_page=True)
    report["phone_scroll_width"] = ph.evaluate("document.documentElement.scrollWidth")
    report["no_data_cells"] = pg.evaluate("document.querySelectorAll('.nd').length")
    b.close()
report["console_errors"] = errors[:6]
print(json.dumps(report, indent=1))
sys.exit(1 if errors or report["desktop_scroll_width"] > 1280 or report["phone_scroll_width"] > 400 else 0)
