import re
from typing import Any, Dict, List

from playwright.sync_api import BrowserContext, Response

from app.scrapers.base import PostItem, ResolvedMedia, ScrapeResult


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
        is_video = note.get("type") == "video"
        note_type = "视频" if is_video else "图文"

        items.append(
            PostItem(
                post_id=note_id,
                title=title,
                post_url=post_url,
                cover_url=cover_url,
                published_hint=note_type,
                media_type="video" if is_video else "image",
                image_urls=[cover_url] if (cover_url and not is_video) else [],
            )
        )
    return items


def parse_xhs_detail_payload(payload: Dict[str, Any]) -> ResolvedMedia:
    """Extract playable MP4 URL or high-res image URLs from /api/sns/web/v1/feed."""
    data = payload.get("data") or {}
    items = data.get("items") or []
    if not items or not isinstance(items[0], dict):
        return ResolvedMedia(ok=False, error="未返回笔记详情")

    note_card = items[0].get("note_card") or {}
    note_type = note_card.get("type", "")

    # Try video first
    video_info = note_card.get("video") or {}
    media = video_info.get("media") or {}
    stream = media.get("stream") or {}
    for codec in ("h264", "h265", "av1"):
        entries = stream.get(codec) or []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            master = str(entry.get("master_url") or "").strip()
            if master.startswith("http"):
                return ResolvedMedia(ok=True, media_type="video", video_url=master)
            backups = entry.get("backup_urls") or []
            for b in backups:
                if isinstance(b, str) and b.startswith("http"):
                    return ResolvedMedia(ok=True, media_type="video", video_url=b)

    # Image gallery
    image_list = note_card.get("image_list") or []
    urls: List[str] = []
    for img in image_list:
        if not isinstance(img, dict):
            continue
        u = str(img.get("url_default") or img.get("url") or "").strip()
        if not u:
            info_list = img.get("info_list") or []
            for info in info_list:
                if isinstance(info, dict) and info.get("url"):
                    u = str(info["url"]).strip()
                    break
        if u.startswith("http") and u not in urls:
            urls.append(u)

    if urls:
        return ResolvedMedia(
            ok=True,
            media_type="video" if note_type == "video" else "image",
            image_urls=urls,
        )

    return ResolvedMedia(ok=False, error="未能从接口提取视频或图片地址")


def scrape_xiaohongshu_profile(context: BrowserContext, profile_url: str) -> ScrapeResult:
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

        if not api_posts:
            page.mouse.wheel(0, 600)
            page.wait_for_timeout(2500)

        if api_posts:
            return ScrapeResult(ok=True, posts=api_posts)

        body_text = page.locator("body").inner_text(timeout=5000)
        if any(k in body_text for k in ("扫码登录", "登录后查看", "安全验证", "请完成验证")):
            return ScrapeResult(
                ok=False,
                error="小红书触发登录或安全验证，请点击顶部「登录小红书」重新扫码。",
                need_login=True,
            )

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
                    media_type="image",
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


def resolve_xhs_post_media(context: BrowserContext, post_url: str) -> ResolvedMedia:
    """Open a Xiaohongshu note page in Playwright to extract playable MP4 or full gallery images."""
    resolved_holder: List[ResolvedMedia] = []
    page = context.new_page()

    def _on_response(response: Response) -> None:
        if "/api/sns/web/v1/feed" not in response.url:
            return
        try:
            if response.status == 200:
                res = parse_xhs_detail_payload(response.json())
                if res.ok:
                    resolved_holder.append(res)
        except Exception:
            pass

    page.on("response", _on_response)

    try:
        page.goto(post_url, wait_until="domcontentloaded", timeout=35000)
        page.wait_for_timeout(3500)

        if resolved_holder:
            return resolved_holder[0]

        # DOM fallback: check <video> or gallery <img>
        dom_media = page.evaluate(
            """
            () => {
                const video = document.querySelector('video');
                const videoSrc = video ? (video.currentSrc || video.getAttribute('src') || '') : '';
                const imgs = [];
                const seen = new Set();
                document.querySelectorAll('.swiper-slide img, .note-slider-img, .media-container img').forEach(img => {
                    const src = img.getAttribute('src') || '';
                    if (src.startsWith('http') && !seen.has(src)) {
                        seen.add(src);
                        imgs.push(src);
                    }
                });
                return { videoSrc, imgs };
            }
            """
        )

        video_src = str((dom_media or {}).get("videoSrc") or "").strip()
        if video_src.startswith("http"):
            return ResolvedMedia(ok=True, media_type="video", video_url=video_src)

        imgs = [u for u in ((dom_media or {}).get("imgs") or []) if isinstance(u, str) and u.startswith("http")]
        if imgs:
            return ResolvedMedia(ok=True, media_type="image", image_urls=imgs)

        return ResolvedMedia(ok=False, error="未能提取到小红书视频或图片，请检查登录状态后重试。")
    except Exception as exc:
        return ResolvedMedia(ok=False, error=f"解析小红书作品失败: {exc}")
    finally:
        try:
            page.close()
        except Exception:
            pass
