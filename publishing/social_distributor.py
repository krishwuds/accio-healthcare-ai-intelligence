"""Social media content distributor.

Transforms newsletter content into platform-specific formats:
- LinkedIn carousels (data visualizations)
- X/Twitter threads (5-post breakdowns)
- Reddit engagement (monitoring + helpful responses)
"""
import json
import re
from loguru import logger
from config.settings import settings


class SocialDistributor:
    """Transforms and distributes newsletter content to social platforms."""

    def transform_for_linkedin(self, newsletter_content: str, title: str) -> list[dict]:
        """Transform newsletter into LinkedIn carousel slides."""
        sections = self._split_into_sections(newsletter_content)

        slides = [{"text": f"🔮 {title}\n\nSwipe for this week's top healthcare AI signals →", "slide": 0}]

        for i, section in enumerate(sections[:5], 1):
            headline = section.get("headline", "")
            body = section.get("body", "")[:280]
            slides.append({
                "text": f"📊 Signal #{i}\n\n{headline}\n\n{body}",
                "slide": i,
            })

        slides.append({
            "text": "Want the full analysis with source links?\n\n"
                    "Subscribe to our free newsletter (link in comments) 👇\n\n"
                    "#HealthcareAI #HealthTech #AI #MedTech",
            "slide": len(slides),
        })

        logger.info(f"LinkedIn: created {len(slides)} carousel slides")
        return slides

    def transform_for_twitter(self, newsletter_content: str, title: str) -> list[str]:
        """Transform newsletter into a Twitter/X thread."""
        sections = self._split_into_sections(newsletter_content)

        thread = [f"🔮 {title}\n\nA thread on this week's biggest healthcare AI signals 🧵👇"]

        for i, section in enumerate(sections[:4], 1):
            headline = section.get("headline", "")
            body = section.get("body", "")[:200]
            thread.append(f"{i}/ {headline}\n\n{body}")

        thread.append(
            f"{len(thread)}/ Want the full deep-dive with sources?\n\n"
            "Subscribe free → [newsletter link]\n\n"
            "#HealthcareAI #HealthTech #MedTech"
        )

        logger.info(f"Twitter: created {len(thread)}-post thread")
        return thread

    def get_reddit_topics(self, newsletter_content: str) -> list[dict]:
        """Extract topics suitable for Reddit engagement."""
        sections = self._split_into_sections(newsletter_content)

        topics = []
        subreddits = [
            "r/healthIT", "r/MachineLearning", "r/artificial",
            "r/medicine", "r/medicaldevices", "r/HealthTech",
        ]

        for section in sections[:3]:
            headline = section.get("headline", "")
            body = section.get("body", "")

            # Determine best subreddit match
            best_sub = "r/healthIT"  # default
            if any(kw in body.lower() for kw in ["machine learning", "deep learning", "neural"]):
                best_sub = "r/MachineLearning"
            elif any(kw in body.lower() for kw in ["fda", "clearance", "device"]):
                best_sub = "r/medicaldevices"
            elif any(kw in body.lower() for kw in ["clinical", "hospital", "patient"]):
                best_sub = "r/medicine"

            topics.append({
                "subreddit": best_sub,
                "title": headline,
                "comment_body": f"{body[:500]}\n\nSource: [Accio Healthcare AI Newsletter]",
                "keywords": self._extract_keywords(body),
            })

        logger.info(f"Reddit: identified {len(topics)} engagement opportunities")
        return topics

    def post_to_linkedin(self, slides: list[dict]) -> bool:
        """Post carousel to LinkedIn (requires API token)."""
        if not settings.linkedin_access_token:
            logger.warning("LinkedIn token not configured — skipping post")
            return False

        # LinkedIn API posting would go here
        # For now, save to file for manual posting
        output_path = settings.output_dir / "linkedin_post.json"
        output_path.write_text(json.dumps(slides, indent=2))
        logger.info(f"LinkedIn content saved to {output_path}")
        return True

    def post_to_twitter(self, thread: list[str]) -> bool:
        """Post thread to X/Twitter."""
        if not settings.twitter_bearer_token:
            logger.warning("Twitter token not configured — skipping post")
            return False

        output_path = settings.output_dir / "twitter_thread.json"
        output_path.write_text(json.dumps(thread, indent=2))
        logger.info(f"Twitter thread saved to {output_path}")
        return True

    def _split_into_sections(self, content: str) -> list[dict]:
        """Split markdown content into sections."""
        sections = []
        current = {"headline": "", "body": ""}

        for line in content.split("\n"):
            if line.startswith("## ") or line.startswith("### "):
                if current["headline"]:
                    sections.append(current)
                current = {"headline": line.lstrip("#").strip(), "body": ""}
            else:
                current["body"] += line + "\n"

        if current["headline"]:
            sections.append(current)

        return sections

    def _extract_keywords(self, text: str) -> list[str]:
        """Extract relevant keywords from text."""
        keywords = []
        keyword_map = {
            "FDA": "fda", "patent": "patents", "clearance": "regulatory",
            "funding": "investment", "AI": "artificial-intelligence",
            "radiology": "medical-imaging", "NLP": "nlp",
            "clinical trial": "clinical-trials", "startup": "startups",
        }
        for kw, tag in keyword_map.items():
            if kw.lower() in text.lower():
                keywords.append(tag)
        return keywords
