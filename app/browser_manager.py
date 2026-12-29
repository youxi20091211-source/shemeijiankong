from contextlib import contextmanager
from typing import Iterator

from playwright.sync_api import BrowserContext, sync_playwright

from app.config import PLATFORMS, get_profile_dir

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
)

STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', {
    get: () => undefined
});
"""


@contextmanager
def open_persistent_context(
    platform: str,
    headless: bool = True,
    browser_channel: str = "msedge",
) -> Iterator[BrowserContext]:
    """
    Launch a persistent Playwright browser context for the given platform.
    Defaults to Win11 built-in Microsoft Edge ('msedge') so no extra browser
    download is required. Falls back to bundled Chromium if selected.
    """
    profile_dir = get_profile_dir(platform)
    profile_dir.mkdir(parents=True, exist_ok=True)

    launch_kwargs = {
        "user_data_dir": str(profile_dir),
        "headless": headless,
        "viewport": {"width": 1366, "height": 860},
        "locale": "zh-CN",
        "timezone_id": "Asia/Shanghai",
        "user_agent": USER_AGENT,
        "args": [
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--no-default-browser-check",
        ],
    }
    if browser_channel in ("msedge", "chrome"):
        launch_kwargs["channel"] = browser_channel

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(**launch_kwargs)
        context.add_init_script(STEALTH_INIT_SCRIPT)
        try:
            yield context
        finally:
            context.close()


def interactive_login(platform: str, browser_channel: str = "msedge") -> None:
    """
    Open a visible browser window so the user can scan QR code and sign in.
    Blocks until the user closes the browser window, automatically persisting
    cookies and localStorage into the platform profile directory.
    """
    login_url = PLATFORMS[platform]["login_url"]
    with open_persistent_context(
        platform=platform,
        headless=False,
        browser_channel=browser_channel,
    ) as context:
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(login_url, wait_until="domcontentloaded", timeout=45000)
        # Wait until the user closes the page / browser window
        try:
            page.wait_for_event("close", timeout=0)
        except Exception:
            pass
