"""Beehiiv API v2 client for newsletter publishing.

Handles creating drafts, scheduling, and publishing.
"""
import httpx
import markdown
from datetime import datetime, timezone
from loguru import logger

from config.settings import settings


class BeehiivClient:
    """Publishes newsletters via Beehiiv API v2."""

    def __init__(self):
        self.api_key = settings.beehiiv_api_key
        self.pub_id = settings.beehiiv_publication_id
        self.base_url = f"{settings.beehiiv_base_url}/publications/{self.pub_id}"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def create_draft(self, title: str, content_md: str, tags: list[str] = None) -> dict | None:
        """Create a draft post in Beehiiv (not published yet)."""
        if not self.api_key:
            logger.warning("Beehiiv API key not set — saving draft locally only")
            return None

        content_html = markdown.markdown(
            content_md,
            extensions=["extra", "codehilite", "toc"],
        )

        payload = {
            "title": title,
            "subtitle": "",
            "content": [
                {
                    "type": "html",
                    "html": content_html,
                }
            ],
            "status": "draft",
            "tags": tags or [],
        }

        try:
            with httpx.Client(timeout=30, headers=self.headers) as client:
                resp = client.post(f"{self.base_url}/posts", json=payload)
                resp.raise_for_status()
                data = resp.json()
                post_id = data.get("data", {}).get("id", "")
                logger.info(f"Beehiiv draft created: {post_id}")
                return data.get("data", {})
        except Exception as e:
            logger.error(f"Beehiiv draft creation failed: {e}")
            return None

    def publish_post(self, post_id: str) -> bool:
        """Publish a draft post."""
        try:
            with httpx.Client(timeout=30, headers=self.headers) as client:
                resp = client.put(
                    f"{self.base_url}/posts/{post_id}",
                    json={"status": "confirmed"},
                )
                resp.raise_for_status()
                logger.info(f"Beehiiv post published: {post_id}")
                return True
        except Exception as e:
            logger.error(f"Beehiiv publish failed: {e}")
            return False

    def schedule_post(self, post_id: str, send_at: datetime) -> bool:
        """Schedule a post for future delivery."""
        try:
            with httpx.Client(timeout=30, headers=self.headers) as client:
                resp = client.put(
                    f"{self.base_url}/posts/{post_id}",
                    json={
                        "status": "confirmed",
                        "publish_date": int(send_at.timestamp()),
                    },
                )
                resp.raise_for_status()
                logger.info(f"Beehiiv post scheduled: {post_id} for {send_at}")
                return True
        except Exception as e:
            logger.error(f"Beehiiv schedule failed: {e}")
            return False

    def get_post(self, post_id: str) -> dict | None:
        """Retrieve a post by ID."""
        try:
            with httpx.Client(timeout=30, headers=self.headers) as client:
                resp = client.get(f"{self.base_url}/posts/{post_id}")
                resp.raise_for_status()
                return resp.json().get("data", {})
        except Exception as e:
            logger.error(f"Beehiiv get post failed: {e}")
            return None

    def list_posts(self, status: str = "draft", limit: int = 10) -> list[dict]:
        """List posts by status."""
        try:
            with httpx.Client(timeout=30, headers=self.headers) as client:
                resp = client.get(
                    f"{self.base_url}/posts",
                    params={"status": status, "limit": limit},
                )
                resp.raise_for_status()
                return resp.json().get("data", [])
        except Exception as e:
            logger.error(f"Beehiiv list posts failed: {e}")
            return []
