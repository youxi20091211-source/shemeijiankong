import re
from typing import Any, Dict, List

from playwright.sync_api import BrowserContext, Response

from app.scrapers.base import PostItem, ScrapeResult


def parse_xhs_api_payload(payload: Dict[str, Any]) -> List[PostItem]:
    """Parse notes from Xiaohongshu /api/sns/web/v1/user_posted JSON response."""
    data = payload.get("data") or {}
    notes = data.get("notes") or []
    items: List[PostItem] = []

    for note in notes:
        if not isinstance(note, dict):
            continue
        note_id = str(note.get("note_id") or note.get("id") or "").strip()
        if not note_id:
            continue
        title = str(note.get("display_title") or note.get("title") or "").strip()
        if not title:
            title = f"小红书笔记 {note_id[:8]}"

        xsec_token = str(note.get("xsec_token") or "").strip()
        if xsec_token:
            post_url = (
                f"https://www.xiaohongshu.com/explore/{note_id}"
                f"?xsec_token={xsec_token}&xsec_source=pc_user"
            )
        else:
            post_url = f"https://www.xiaohongshu.com/explore/{note_id}"

        cover = note.get("cover") or {}
        cover_url = str(cover.get("url_default") or cover.get("url") or "").strip()
        note_type = "视频" if note.get("type") == "video" else "图文"

        items.append(
            PostItem(
                post_id=note_id,
                title=title,
                post_url=post_url,
                cover_url=cover_url,
                published_hint=note_type,
            )
        )
    return items


def scrape_xiaohongshu_profile(context: BrowserContext, profile_url: str) -> ScrapeResult:
    """
    Fetch latest notes from a Xiaohongshu creator profile page.
    Strategy:
      1. Intercept /api/sns/web/v1/user_posted JSON response (cleanest + includes xsec_token).
      2. Fall back to DOM card extraction if the API call wasn't intercepted.
    """
    api_posts: List[PostItem] = []
    seen_ids = set()

    page = context.new_page()

    def _on_response(response: Response) -> None:
        if "/api/sns/web/v1/user_posted" not in response.url:
            return
        try:
            if response.status == 200:
                payload = response.json()
                for item in parse_xhs_api_payload(payload):
                    if item.post_id not in seen_ids:
                        seen_ids.add(item.post_id)
                        api_posts.append(item)
        except Exception:
            pass

    page.on("response", _on_response)

    try:
        page.goto(profile_url, wait_until="domcontentloaded", timeout=35000)
        page.wait_for_timeout(3500)

        # Scroll slightly to trigger lazy loading if needed
        if not api_posts:
            page.mouse.wheel(0, 600)
            page.wait_for_timeout(2500)

        if api_posts:
            return ScrapeResult(ok=True, posts=api_posts)

        # Check for login wall or captcha
        body_text = page.locator("body").inner_text(timeout=5000)
        if any(k in body_text for k in ("扫码登录", "登录后查看", "安全验证", "请完成验证")):
            return ScrapeResult(
                ok=False,
                error="小红书触发登录或安全验证，请点击顶部「登录小红书」重新扫码。",
                need_login=True,
            )

        # Fallback: DOM extraction
        dom_items = page.evaluate(
            """
            () => {
                const results = [];
                const seen = new Set();
                const links = document.querySelectorAll('a[href*="/explore/"], a[href*="/user/profile/"]');
                for (const a of links) {
                    const href = a.getAttribute('href') || '';
                    const match = href.match(/\\/(?:explore|user\\/profile\\/[^/]+)\\/([a-zA-Z0-9]{20,})/);
                    if (!match) continue;
                    const noteId = match[1];
                    if (seen.has(noteId)) continue;
                    seen.add(noteId);

                    const card = a.closest('section, .note-item, div') || a;
                    const titleEl = card.querySelector('.title, .footer span, span');
                    const title = (titleEl ? titleEl.textContent : a.textContent || '').trim();
                    const imgEl = card.querySelector('img');
                    const cover = imgEl ? (imgEl.getAttribute('src') || '') : '';
                    const fullUrl = href.startsWith('http') ? href : ('https://www.xiaohongshu.com' + href);
                    results.push({ post_id: noteId, title, post_url: fullUrl, cover_url: cover });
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
            title = re.sub(r"\s+", " ", str(row.get("title", "")).strip()) or f"小红书笔记 {pid[:8]}"
            posts.append(
                PostItem(
                    post_id=pid,
                    title=title,
                    post_url=str(row.get("post_url", f"https://www.xiaohongshu.com/explore/{pid}")),
                    cover_url=str(row.get("cover_url", "")),
                )
            )

        if not posts:
            return ScrapeResult(
                ok=False,
                error="未解析到小红书作品，可能是主页链接无效、页面结构变更或登录态已过期。",
            )

        return ScrapeResult(ok=True, posts=posts)
    except Exception as exc:
        return ScrapeResult(ok=False, error=f"小红书抓取异常: {exc}")
    finally:
        try:
            page.close()
        except Exception:
            pass
