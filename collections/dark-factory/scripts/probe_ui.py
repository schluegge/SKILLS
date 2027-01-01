"""Optional synthetic Chromium exercise. No account, external site or customer data."""

import hashlib
import json
import shutil

from playwright.sync_api import sync_playwright


def exercise(browser, updated=False, broken=False):
    context = browser.new_context(viewport={"width": 640, "height": 360}, offline=True)
    page = context.new_page()
    page.set_content(
        """<style>button:focus {outline:none}</style><button onclick="document.querySelector('output').value='Reserved'">Reserve</button><output></output>"""
    )
    if updated:
        page.evaluate("""() => {
            const button=document.querySelector('button')
            button.outerHTML=button.outerHTML.replace('Reserve</button>','Book</button>')
        }""")
    if broken:
        page.evaluate("document.querySelector('button').tabIndex=-1")
    page.keyboard.press("Tab")
    focus = page.evaluate("document.activeElement.tagName")
    pixels = hashlib.sha256(page.screenshot()).hexdigest()
    page.keyboard.press("Enter")
    state = page.locator("output").text_content()
    context.close()
    return dict(state=state, focus=focus, pixels=pixels)


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        before = exercise(browser)
        updated = exercise(browser, True)
        broken = exercise(browser, True, True)
        browser.close()
    if not (
        before["state"] == updated["state"] == "Reserved"
        and updated["pixels"] == broken["pixels"]
        and updated["focus"] != broken["focus"]
        and broken["state"] != "Reserved"
    ):
        raise ValueError("The fixture failed to expose a keyboard-only regression")
    print(json.dumps(dict(before=before, after_change=updated, fault=broken)))


if __name__ == "__main__":
    main()
