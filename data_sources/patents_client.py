"""Google Patents API client.

Tracks AI patent filings from USPTO/EPO for stealth startup signals.
"""
import hashlib
import httpx
from datetime import datetime, timedelta, timezone
from typing import Optional
from loguru import logger

from config.settings import settings


PATENT_QUERIES = [
    "artificial intelligence medical diagnosis",
    "machine learning clinical decision",
    "deep learning radiology",
    "AI drug discovery",
    "natural language processing health records",
    "computer vision pathology",
    "surgical robot artificial intelligence",
    "AI wearable health",
]


class PatentsClient:
    """Fetches healthcare AI patent filings via Google Patents."""

    BASE_URL = "https://serpapi.com/search.json"  # Using SerpAPI for patent search

    def __init__(self, days_back: int = 30):
        self.api_key = settings.google_api_key
        self.days_back = days_back

    def fetch_patents(self, custom_queries: Optional[list[str]] = None) -> list[dict]:
        """Fetch recent healthcare AI patent filings."""
        if not self.api_key:
            logger.warning("Google API key not set — skipping patents")
            return []

        queries = custom_queries or PATENT_QUERIES
        all_patents = []
        seen_ids = set()

        for query in queries:
            try:
                patents = self._search_patents(query)
                for patent in patents:
                    pid = patent.get("id", "")
                    if pid not in seen_ids:
                        seen_ids.add(pid)
                        all_patents.append(patent)
            except Exception as e:
                logger.warning(f"Patent search failed for '{query}': {e}")
                continue

        logger.info(f"Patents: fetched {len(all_patents)} filings")
        return all_patents

    def _search_patents(self, query: str) -> list[dict]:
        """Search Google Patents for a query."""
        params = {
            "engine": "google_patents",
            "q": query,
            "api_key": self.api_key,
            "num": 10,
        }

        with httpx.Client(timeout=30) as client:
            resp = client.get(self.BASE_URL, params=params)
            resp.raise_for_status()
            data = resp.json()

        results = []
        for item in data.get("organic_results", []):
            results.append({
                "id": f"patent_{hashlib.md5(item.get('patent_id', '').encode()).hexdigest()[:12]}",
                "source": "patents",
                "title": item.get("title", ""),
                "summary": item.get("snippet", ""),
                "url": item.get("link", ""),
                "patent_id": item.get("patent_id", ""),
                "assignee": item.get("assignee", ""),
                "filing_date": item.get("filing_date", ""),
                "matched_query": query,
                "raw_data": {
                    "inventor": item.get("inventor", ""),
                    "publication_date": item.get("publication_date", ""),
                    "grant_date": item.get("grant_date", ""),
                },
            })
        return results
