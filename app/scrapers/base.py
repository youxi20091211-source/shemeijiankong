from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class PostItem:
    post_id: str
    title: str
    post_url: str
    cover_url: str = ""
    published_hint: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {
            "post_id": self.post_id,
            "title": self.title,
            "post_url": self.post_url,
            "cover_url": self.cover_url,
            "published_hint": self.published_hint,
        }


@dataclass
class ScrapeResult:
    ok: bool
    posts: List[PostItem] = field(default_factory=list)
    error: str = ""
    need_login: bool = False
