"""Job boards and earnings transcript data sources.

Job boards: Tracks where hospitals are hiring clinical AI engineers.
Earnings: Scrapes SEC EDGAR for AI keyword frequency in health-tech calls.
"""
import hashlib
import httpx
from datetime import datetime, timezone
from typing import Optional
from loguru import logger
from bs4 import BeautifulSoup


class JobBoardsClient:
    """Scrapes health-tech job boards for AI adoption signals."""

    SEARCH_QUERIES = [
        {"title": "clinical AI engineer", "location": ""},
        {"title": "machine learning healthcare", "location": ""},
        {"title": "radiology AI", "location": ""},
        {"title": "NLP clinical", "location": ""},
        {"title": "health informatics AI", "location": ""},
    ]

    def __init__(self):
        self.headers = {
            "User-Agent": "AccioBot/1.0 (Healthcare AI Research)"
        }

    def fetch_jobs(self, custom_queries: Optional[list] = None) -> list[dict]:
        """Fetch health AI job postings from public sources."""
        queries = custom_queries or self.SEARCH_QUERIES
        all_jobs = []

        for query in queries:
            try:
                jobs = self._search_indeed_rss(query["title"])
                all_jobs.extend(jobs)
            except Exception as e:
                logger.warning(f"Job search failed for '{query['title']}': {e}")

        # Deduplicate
        seen = set()
        unique = []
        for job in all_jobs:
            if job["id"] not in seen:
                seen.add(job["id"])
                unique.append(job)

        logger.info(f"Jobs: fetched {len(unique)} health AI positions")
        return unique

    def _search_indeed_rss(self, query: str) -> list[dict]:
        """Search via Indeed RSS feed (public, no API key)."""
        import feedparser

        url = f"https://www.indeed.com/rss?q={query.replace(' ', '+')}&sort=date"
        feed = feedparser.parse(url)
        results = []

        for entry in feed.entries[:10]:
            results.append({
                "id": f"job_{hashlib.md5(entry.get('link', '').encode()).hexdigest()[:12]}",
                "source": "jobs",
                "title": entry.get("title", ""),
                "summary": BeautifulSoup(entry.get("summary", ""), "html.parser").get_text()[:500],
                "url": entry.get("link", ""),
                "company": entry.get("source", {}).get("title", "Unknown"),
                "published": entry.get("published", ""),
                "matched_query": query,
                "raw_data": {
                    "location": entry.get("title", "").split(" - ")[-1] if " - " in entry.get("title", "") else "",
                },
            })
        return results

    def compute_adoption_score(self, jobs: list[dict]) -> dict:
        """Compute an adoption score based on job postings."""
        total = len(jobs)
        by_company = {}
        for job in jobs:
            company = job.get("company", "Unknown")
            by_company[company] = by_company.get(company, 0) + 1

        return {
            "total_postings": total,
            "unique_companies": len(by_company),
            "top_hirers": sorted(by_company.items(), key=lambda x: x[1], reverse=True)[:10],
            "computed_at": datetime.now(timezone.utc).isoformat(),
        }


class EarningsScraperClient:
    """Scrapes SEC EDGAR for health-tech earnings transcripts.

    Tracks AI keyword frequency to build a proprietary index.
    """

    SEC_BASE = "https://efts.sec.gov/LATEST/search-index"
    EDGAR_FULL_TEXT = "https://efts.sec.gov/LATEST/search-index"

    # Health-tech companies to track
    TRACKED_TICKERS = [
        "VEEV",   # Veeva Systems
        "TDOC",   # Teladoc
        "ISRG",   # Intuitive Surgical
        "DXCM",   # DexCom
        "HIMS",   # Hims & Hers
        "DOCS",   # Doximity
        "GDRX",   # GoodRx
        "CERT",   # Certara
        "SDGR",   # Schrodinger
        "RXRX",   # Recursion Pharmaceuticals
    ]

    AI_KEYWORDS = [
        "artificial intelligence", "machine learning", "deep learning",
        "neural network", "generative ai", "large language model",
        "natural language processing", "computer vision", "AI-powered",
        "automated", "algorithm", "predictive analytics",
    ]

    def __init__(self):
        self.headers = {
            "User-Agent": "AccioBot/1.0 research@accio.ai",
            "Accept": "application/json",
        }

    def fetch_transcripts(self) -> list[dict]:
        """Fetch recent earnings filings from SEC EDGAR."""
        results = []

        for ticker in self.TRACKED_TICKERS:
            try:
                filings = self._search_edgar(ticker)
                for filing in filings:
                    ai_score = self._compute_ai_keyword_score(filing.get("text", ""))
                    if ai_score > 0:
                        filing["ai_keyword_score"] = ai_score
                        results.append(filing)
            except Exception as e:
                logger.warning(f"EDGAR search failed for {ticker}: {e}")

        logger.info(f"Earnings: found {len(results)} filings with AI mentions")
        return results

    def _search_edgar(self, ticker: str) -> list[dict]:
        """Search EDGAR full-text search for a ticker's recent 10-Q/10-K."""
        url = "https://efts.sec.gov/LATEST/search-index"
        params = {
            "q": f'"{ticker}" AND "artificial intelligence"',
            "dateRange": "custom",
            "startdt": "2024-01-01",
            "forms": "10-K,10-Q,8-K",
        }

        try:
            with httpx.Client(timeout=30, headers=self.headers) as client:
                resp = client.get(url, params=params)
                if resp.status_code != 200:
                    return []
                data = resp.json()

            results = []
            for hit in data.get("hits", {}).get("hits", [])[:5]:
                source = hit.get("_source", {})
                results.append({
                    "id": f"earnings_{hashlib.md5(source.get('file_num', '').encode()).hexdigest()[:12]}",
                    "source": "earnings",
                    "title": f"{ticker}: {source.get('form_type', '')} Filing",
                    "summary": source.get("title", ""),
                    "url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}",
                    "ticker": ticker,
                    "form_type": source.get("form_type", ""),
                    "filing_date": source.get("file_date", ""),
                    "text": source.get("text", "")[:5000],
                    "matched_query": f"earnings_{ticker}",
                    "raw_data": source,
                })
            return results
        except Exception:
            return []

    def _compute_ai_keyword_score(self, text: str) -> int:
        """Count AI-related keyword occurrences in text."""
        text_lower = text.lower()
        score = 0
        for kw in self.AI_KEYWORDS:
            score += text_lower.count(kw)
        return score

    def build_ai_index(self, filings: list[dict]) -> dict:
        """Build the proprietary AI keyword frequency index."""
        index = {}
        for filing in filings:
            ticker = filing.get("ticker", "")
            score = filing.get("ai_keyword_score", 0)
            if ticker not in index:
                index[ticker] = {"scores": [], "ticker": ticker}
            index[ticker]["scores"].append({
                "date": filing.get("filing_date", ""),
                "score": score,
                "form_type": filing.get("form_type", ""),
            })

        # Compute trends
        for ticker, data in index.items():
            scores = [s["score"] for s in data["scores"]]
            data["avg_score"] = sum(scores) / len(scores) if scores else 0
            data["max_score"] = max(scores) if scores else 0
            data["filing_count"] = len(scores)

        return index
    


import hashlib
import feedparser
from bs4 import BeautifulSoup
from loguru import logger


class FundingNewsClient:
    QUERIES = [
        "healthcare AI funding startup",
        "medical AI startup raises",
        "radiology AI funding",
        "clinical AI startup funding",
    ]

    def fetch_funding_news(self, limit_per_query: int = 5):
        all_items = []

        for query in self.QUERIES:
            try:
                url = f"https://news.google.com/rss/search?q={query.replace(' ', '+')}&hl=en-US&gl=US&ceid=US:en"
                feed = feedparser.parse(url)

                for entry in feed.entries[:limit_per_query]:
                    title = entry.get("title", "")
                    link = entry.get("link", "")
                    summary = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ")

                    all_items.append({
                        "id": f"funding_{hashlib.md5((title + link).encode()).hexdigest()[:10]}",
                        "source": "funding",
                        "title": title,
                        "summary": summary[:300],
                        "url": link,
                    })

            except Exception as e:
                logger.warning(f"Funding fetch error: {e}")

        logger.info(f"Fetched {len(all_items)} funding signals")
        return all_items