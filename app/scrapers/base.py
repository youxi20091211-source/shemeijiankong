from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class PostItem:
    post_id: str
    title: str
    post_url: str
    cover_url: str = ""
    published_hint: str = ""
    media_type: str = "unknown"  # video | image | unknown
    video_url: str = ""
    image_urls: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "post_id": self.post_id,
            "title": self.title,
            "post_url": self.post_url,
            "cover_url": self.cover_url,
            "published_hint": self.published_hint,
            "media_type": self.media_type,
            "video_url": self.video_url,
            "image_urls": self.image_urls,
        }


@dataclass
class ScrapeResult:
    ok: bool
    posts: List[PostItem] = field(default_factory=list)
    error: str = ""
    need_login: bool = False


@dataclass
class ResolvedMedia:
    ok: bool
    media_type: str = "unknown"  # video | image
    video_url: str = ""
    image_urls: List[str] = field(default_factory=list)
    error: str = ""
