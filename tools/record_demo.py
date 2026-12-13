"""Record a demo of the Streamlit app with Playwright (backup demo video)."""
import time
from playwright.sync_api import sync_playwright

URL = "http://localhost:8501"
OUT = "/home/claude/video/raw"


def pause(s):
    time.sleep(s)


def smooth_scroll(page, total, steps=30, wait=0.04):
    for _ in range(steps):
        page.mouse.wheel(0, total / steps)
        time.sleep(wait)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1600, "height": 900}, record_video_dir=OUT,
                        record_video_size={"width": 1600, "height": 900})
    page = ctx.new_page()
    page.goto(URL)
    page.get_by_text("Automated Master Plan Generator").wait_for(timeout=60000)
    pause(4)
    # 1. one option, spine layout on the Test Area
    page.get_by_role("button", name="Generate").click()
    page.get_by_text("Options, best first").wait_for(timeout=180000)
    pause(2)
    page.mouse.move(800, 500)
    smooth_scroll(page, 700)
    pause(5)
    smooth_scroll(page, 700)
    pause(4)
    smooth_scroll(page, 900)
    pause(4)
    page.mouse.wheel(0, -6000)
    pause(2)
    # 2. compare all four layout types
    page.get_by_text("Compare options").click()
    pause(2)
    page.get_by_role("button", name="Generate").click()
    pause(3)
    page.get_by_text("Ranked: passes every LDA check first").wait_for(timeout=300000)
    pause(2)
    smooth_scroll(page, 450)
    pause(5)
    smooth_scroll(page, 600)
    pause(5)
    page.mouse.wheel(0, -6000)
    pause(1)
    # 3. benchmark site, radial layout
    page.locator("[data-testid='stSelectbox']").filter(has_text="Sample").first.click()
    pause(1)
    page.get_by_text("Serene / Nafeeshan benchmark site (639 kanal)").click()
    pause(2)
    page.get_by_text("One option").click()
    pause(2)
    page.locator("[data-testid='stSelectbox']").filter(has_text="Layout type").first.click()
    pause(1)
    page.get_by_text("Radial (rings round a park)").click()
    pause(1)
    page.get_by_role("button", name="Generate").click()
    pause(3)
    pause(25)
    pause(2)
    smooth_scroll(page, 700)
    pause(6)
    smooth_scroll(page, 1300)
    pause(4)
    ctx.close()
    b.close()
print("done")
