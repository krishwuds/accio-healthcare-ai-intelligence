"""ArXiv pre-print intelligence client.

Scans healthcare AI papers 6-12 months before peer review.
Free API, no key needed.
"""
import arxiv
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional
from loguru import logger


HEALTHCARE_AI_QUERIES = [
    "healthcare artificial intelligence",
    "medical imaging deep learning",
    "clinical NLP",
    "drug discovery machine learning",
    "radiology AI",
    "pathology computer vision",
    "electronic health records NLP",
    "FDA artificial intelligence",
    "surgical robotics",
    "wearable health monitoring AI",
]


class ArxivClient:
    """Fetches and filters healthcare AI pre-prints from ArXiv."""

    def __init__(self, max_results_per_query: int = 20, days_back: int = 7):
        self.max_results = max_results_per_query
        self.days_back = days_back
        self.client = arxiv.Client()

    def fetch_papers(self, custom_queries: Optional[list[str]] = None) -> list[dict]:
        """Fetch recent healthcare AI papers."""
        queries = custom_queries or HEALTHCARE_AI_QUERIES
        all_papers = []
        seen_ids = set()
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.days_back)

        for query in queries:
            try:
                search = arxiv.Search(
                    query=query,
                    max_results=self.max_results,
                    sort_by=arxiv.SortCriterion.SubmittedDate,
                    sort_order=arxiv.SortOrder.Descending,
                )
                for result in self.client.results(search):
                    paper_id = result.entry_id.split("/")[-1]
                    if paper_id in seen_ids:
                        continue
                    if result.published.replace(tzinfo=timezone.utc) < cutoff:
                        continue

                    seen_ids.add(paper_id)
                    all_papers.append(self._format_paper(result, query))

            except Exception as e:
                logger.warning(f"ArXiv query failed for '{query}': {e}")
                continue

        logger.info(f"ArXiv: fetched {len(all_papers)} papers from {len(queries)} queries")
        return all_papers

    def _format_paper(self, result, matched_query: str) -> dict:
        """Format an ArXiv result into a standardized signal dict."""
        return {
            "id": f"arxiv_{hashlib.md5(result.entry_id.encode()).hexdigest()[:12]}",
            "source": "arxiv",
            "title": result.title,
            "summary": result.summary[:1000],
            "authors": [a.name for a in result.authors[:5]],
            "categories": result.categories,
            "url": result.entry_id,
            "pdf_url": result.pdf_url,
            "published": result.published.isoformat(),
            "matched_query": matched_query,
            "raw_data": {
                "doi": result.doi,
                "comment": result.comment,
                "journal_ref": result.journal_ref,
            },
        }
