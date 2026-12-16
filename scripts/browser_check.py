"""Optional UI smoke test against a local running instance with Playwright."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def main() -> None:
    target = Path(os.environ.get("FIQ_SCREENSHOTS", "docs/screens"))
    target.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as api:
        browser = api.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"), headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1200}, reduced_motion="reduce")
        page.set_default_timeout(45000)
        page.goto(os.environ.get("FIQ_URL", "http://127.0.0.1:8506/"))

        def check(text):
            page.get_by_text(text, exact=False).first.wait_for()
            assert not page.locator('[data-testid="stException"]').count()
            print(text, flush=True)

        check("League standings")
        page.locator('[class*="st-key-game_featured"] button:visible').first.wait_for()
        assert page.get_by_role("row").count() == 21
        print(page.locator("body").inner_text()[:530], flush=True)
        for name, marker, file in [
            ("Overview", "League standings", "overview"),
            ("Fixtures", "Matches", None),
            ("Compare clubs", "Head to head", "compare"),
            ("Match analysis", "Form entering the match", None),
            ("Forecasts", "Match probabilities", None),
            ("Model report", "Draws are hard", "evaluation"),
        ]:
            if name != "Overview":
                page.get_by_text(name, exact=True).first.click()
            check(marker)
            if name == "Forecasts":
                page.get_by_text("Multinomial logistic", exact=False).or_(
                    page.get_by_text("Estimates require", exact=False)
                ).first.wait_for()
            if file:
                if name != "Overview":
                    page.locator(".js-plotly-plot").first.wait_for()
                page.evaluate("document.fonts.ready")
                page.evaluate(
                    "Promise.all([...document.images].filter(i=>i.getBoundingClientRect().top<innerHeight).map(i=>i.decode().catch(()=>{})))"
                )
                page.screenshot(path=str(target / f"{file}.png"), animations="disabled")
        browser.close()


if __name__ == "__main__":
    main()
