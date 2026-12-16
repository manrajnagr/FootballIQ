import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    target = Path(os.environ.get("FIQ_SCREENSHOTS", "docs/screens"))
    target.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as api:
        b = api.chromium.launch(headless=True)
        page = b.new_page(viewport={"width": 1440, "height": 1260}, reduced_motion="reduce")
        page.set_default_timeout(40000)
        page.goto(os.getenv("FIQ_URL", "http://127.0.0.1:8506/"))

        def click(label):
            page.get_by_text(label, exact=True).first.click()

        def see(label):
            page.get_by_text(label, exact=False).first.wait_for()
            assert not page.locator('[data-testid="stException"]').count()
            print(label, flush=True)

        def snap(label):
            page.evaluate("document.fonts.ready")
            page.mouse.move(2, 2)
            page.screenshot(path=str(target / f"{label}.png"))

        try:
            see("League standings")
            page.locator('[class*="st-key-game_featured"] button').first.click()
            see("Substitutes")
            assert page.locator(".unit").count() == 22
            snap("lineups")
            for key, marker in [
                ("Stats", "Player stats"),
                ("Timeline", "Substitutions list"),
                ("Heatmaps", "Mapped events"),
                ("Form", "Form entering"),
            ]:
                click(key)
                see(marker)
            click("Back to matches")
            see("League standings")
            click("Player heatmaps")
            see("StatsBomb Open Data")
            see("Mapped events")
            page.locator(".js-plotly-plot").first.wait_for()
            page.locator(".scale").first.wait_for()
            see("Event data provided")
            snap("heatmap")
            page.get_by_role("combobox", name="Action", exact=True).click()
            page.get_by_role("option", name="Pass", exact=True).click()
            see("119")
            page.get_by_role("combobox", name="Period", exact=True).click()
            page.get_by_role("option", name="First half", exact=True).click()
            see("First half")
            print(page.locator("body").inner_text()[-800:], flush=True)
            click("Lineups")
            see("Substitutes")
            click("Back to matches")
            see("League standings")
            click("Fixtures")
            see("Matches")
            see("Page")
            page.locator('[class*="st-key-game_list"] button').first.click()
            see("Scheduled fixture")
        except Exception:
            print(page.locator("body").inner_text()[-1100:])
            raise
        finally:
            b.close()


if __name__ == "__main__":
    main()
