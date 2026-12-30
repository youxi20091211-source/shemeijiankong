from datetime import datetime
import re
from typing import Any, Dict, List

from playwright.sync_api import BrowserContext, Response

from app.scrapers.base import PostItem, ResolvedMedia, ScrapeResult


def _extract_douyin_media_from_aweme(aweme: Dict[str, Any]) -> ResolvedMedia:
    """Extract direct video MP4 URL or photo carousel URLs from an aweme dict."""
    images = aweme.get("images") or []
    is_image_note = aweme.get("aweme_type") == 68 or (isinstance(images, list) and len(images) > 0)

    if is_image_note and images:
        urls: List[str] = []
        for img in images:
            if not isinstance(img, dict):
                continue
            url_list = img.get("url_list") or img.get("download_url_list") or []
            for u in url_list:
                if isinstance(u, str) and u.startswith("http"):
                    if u not in urls:
                        urls.append(u)
                    break
        if urls:
            return ResolvedMedia(ok=True, media_type="image", image_urls=urls)

    video = aweme.get("video") or {}
    for key in ("play_addr_h264", "play_addr", "download_addr"):
        addr = video.get(key) or {}
        url_list = addr.get("url_list") or []
        for u in url_list:
            if isinstance(u, str) and u.startswith("http"):
                return ResolvedMedia(ok=True, media_type="video", video_url=u)

    return ResolvedMedia(ok=False, error="未找到可播放的视频或图片地址")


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

        media = _extract_douyin_media_from_aweme(aweme)
        is_image_note = media.media_type == "image" or aweme.get("aweme_type") == 68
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
        elif media.image_urls:
            cover_url = media.image_urls[0]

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
                media_type="image" if is_image_note else "video",
                video_url=media.video_url if media.ok else "",
                image_urls=media.image_urls if media.ok else [],
            )
        )
    return items


def parse_douyin_detail_payload(payload: Dict[str, Any]) -> ResolvedMedia:
    aweme = payload.get("aweme_detail")
    if not isinstance(aweme, dict):
        return ResolvedMedia(ok=False, error="未返回抖音作品详情")
    return _extract_douyin_media_from_aweme(aweme)


def scrape_douyin_profile(context: BrowserContext, profile_url: str) -> ScrapeResult:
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
                    results.push({ post_id: awemeId, kind, title, post_url: fullUrl, cover_url: cover });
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
            kind = "image" if row.get("kind") == "note" else "video"
            posts.append(
                PostItem(
                    post_id=pid,
                    title=title[:120],
                    post_url=str(row.get("post_url", f"https://www.douyin.com/video/{pid}")),
                    cover_url=str(row.get("cover_url", "")),
                    media_type=kind,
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


def resolve_douyin_post_media(context: BrowserContext, post_url: str) -> ResolvedMedia:
    """Open a Douyin video/note page in Playwright to obtain fresh playable MP4 or images."""
    resolved_holder: List[ResolvedMedia] = []
    page = context.new_page()

    def _on_response(response: Response) -> None:
        if "/aweme/v1/web/aweme/detail/" not in response.url:
            return
        try:
            if response.status == 200:
                res = parse_douyin_detail_payload(response.json())
                if res.ok:
                    resolved_holder.append(res)
        except Exception:
            pass

    page.on("response", _on_response)

    try:
        page.goto(post_url, wait_until="domcontentloaded", timeout=35000)
        page.wait_for_timeout(4000)

        if resolved_holder:
            return resolved_holder[0]

        dom_media = page.evaluate(
            """
            () => {
                const video = document.querySelector('video source, video');
                let videoSrc = '';
                if (video) {
                    videoSrc = video.currentSrc || video.getAttribute('src') || '';
                }
                const imgs = [];
                const seen = new Set();
                document.querySelectorAll('.swiper-slide img, [data-e2e="detail-photo"] img').forEach(img => {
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

        return ResolvedMedia(ok=False, error="未能提取到抖音视频或图片，请检查登录状态后重试。")
    except Exception as exc:
        return ResolvedMedia(ok=False, error=f"解析抖音作品失败: {exc}")
    finally:
        try:
            page.close()
        except Exception:
            pass
