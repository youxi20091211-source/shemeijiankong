from datetime import datetime
import re
from typing import Any, Dict, List

from playwright.sync_api import BrowserContext, Response

from app.scrapers.base import PostItem, ScrapeResult


def parse_douyin_api_payload(payload: Dict[str, Any]) -> List[PostItem]:
    """Parse videos/notes from Douyin /aweme/v1/web/aweme/post/ JSON response."""
    aweme_list = payload.get("aweme_list") or []
    items: List[PostItem] = []

    for aweme in aweme_list:
        if not isinstance(aweme, dict):
            continue
        aweme_id = str(aweme.get("aweme_id") or "").strip()
        if not aweme_id:
            continue

        desc = str(aweme.get("desc") or "").strip()
        title = re.sub(r"\s+", " ", desc) if desc else f"抖音作品 {aweme_id[-8:]}"

        is_image_note = aweme.get("aweme_type") == 68
        post_url = (
            f"https://www.douyin.com/note/{aweme_id}"
            if is_image_note
            else f"https://www.douyin.com/video/{aweme_id}"
        )

        cover_url = ""
        video = aweme.get("video") or {}
        cover = video.get("cover") or {}
        url_list = cover.get("url_list") or []
        if url_list:
            cover_url = str(url_list[0])

        published_hint = ""
        create_time = aweme.get("create_time")
        if isinstance(create_time, (int, float)) and create_time > 0:
            try:
                published_hint = datetime.fromtimestamp(create_time).strftime("%Y-%m-%d %H:%M")
            except Exception:
                published_hint = ""

        items.append(
            PostItem(
                post_id=aweme_id,
                title=title[:120],
                post_url=post_url,
                cover_url=cover_url,
                published_hint=published_hint,
            )
        )
    return items


def scrape_douyin_profile(context: BrowserContext, profile_url: str) -> ScrapeResult:
    """
    Fetch latest videos/notes from a Douyin creator profile page.
    Strategy:
      1. Intercept /aweme/v1/web/aweme/post/ JSON response.
      2. Fall back to DOM extraction of /video/ and /note/ links.
    """
    api_posts: List[PostItem] = []
    seen_ids = set()

    page = context.new_page()

    def _on_response(response: Response) -> None:
        if "/aweme/v1/web/aweme/post/" not in response.url:
            return
        try:
            if response.status == 200:
                payload = response.json()
                for item in parse_douyin_api_payload(payload):
                    if item.post_id not in seen_ids:
                        seen_ids.add(item.post_id)
                        api_posts.append(item)
        except Exception:
            pass

    page.on("response", _on_response)

    try:
        page.goto(profile_url, wait_until="domcontentloaded", timeout=35000)
        page.wait_for_timeout(4000)

        if not api_posts:
            page.mouse.wheel(0, 700)
            page.wait_for_timeout(2500)

        if api_posts:
            return ScrapeResult(ok=True, posts=api_posts)

        body_text = page.locator("body").inner_text(timeout=5000)
        if any(k in body_text for k in ("拖动滑块", "安全验证", "验证码", "验证以继续")):
            return ScrapeResult(
                ok=False,
                error="抖音触发滑块或安全验证，请点击顶部「登录抖音」完成验证后重试。",
                need_login=True,
            )

        dom_items = page.evaluate(
            """
            () => {
                const results = [];
                const seen = new Set();
                const links = document.querySelectorAll('a[href*="/video/"], a[href*="/note/"]');
                for (const a of links) {
                    const href = a.getAttribute('href') || '';
                    const match = href.match(/\\/(video|note)\\/(\\d{15,})/);
                    if (!match) continue;
                    const kind = match[1];
                    const awemeId = match[2];
                    if (seen.has(awemeId)) continue;
                    seen.add(awemeId);

                    const title = (a.getAttribute('title') || a.innerText || '').trim();
                    const imgEl = a.querySelector('img');
                    const cover = imgEl ? (imgEl.getAttribute('src') || '') : '';
                    const fullUrl = `https://www.douyin.com/${kind}/${awemeId}`;
                    results.push({ post_id: awemeId, title, post_url: fullUrl, cover_url: cover });
                }
                return results;
            }
            """
        )

        posts: List[PostItem] = []
        for row in dom_items or []:
            pid = str(row.get("post_id", "")).strip()
            if not pid:
                continue
            title = re.sub(r"\s+", " ", str(row.get("title", "")).strip()) or f"抖音作品 {pid[-8:]}"
            posts.append(
                PostItem(
                    post_id=pid,
                    title=title[:120],
                    post_url=str(row.get("post_url", f"https://www.douyin.com/video/{pid}")),
                    cover_url=str(row.get("cover_url", "")),
                )
            )

        if not posts:
            return ScrapeResult(
                ok=False,
                error="未解析到抖音作品，可能是链接无效、需要登录或触发了风控验证。",
            )

        return ScrapeResult(ok=True, posts=posts)
    except Exception as exc:
        return ScrapeResult(ok=False, error=f"抖音抓取异常: {exc}")
    finally:
        try:
            page.close()
        except Exception:
            pass
