"""Specialized intelligence sources for Accio's differentiated brief.

These clients collect the signals that generic healthcare AI newsletters usually
miss: implementation details, reimbursement blockers, evidence quality, and
post-launch outcome follow-ups.
"""
from __future__ import annotations

import hashlib
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

import feedparser
import httpx
from bs4 import BeautifulSoup
from loguru import logger

from pipeline.production_tracker import production_followup_queries


def _signal_id(prefix: str, value: str) -> str:
    return f"{prefix}_{hashlib.md5(value.encode()).hexdigest()[:12]}"


def _clean_html(value: str) -> str:
    return BeautifulSoup(value or "", "html.parser").get_text(" ", strip=True)


class GoogleNewsSignalClient:
    """Small Google News RSS wrapper for no-key monitoring tracks."""

    def fetch_query(self, source: str, query: str, limit: int = 5) -> list[dict[str, Any]]:
        url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"
        feed = feedparser.parse(url)
        results: list[dict[str, Any]] = []
        for entry in feed.entries[:limit]:
            title = entry.get("title", "")
            link = entry.get("link", "")
            summary = _clean_html(entry.get("summary", ""))[:500]
            if not title or not link:
                continue
            results.append({
                "id": _signal_id(source, title + link),
                "source": source,
                "title": title,
                "summary": summary,
                "url": link,
                "published": entry.get("published", ""),
                "matched_query": query,
                "raw_data": {"feed_source": entry.get("source", {})},
            })
        return results


class ImplementationBriefClient:
    """Finds real implementation details: EHR integration, FHIR, monitoring, workflow."""

    QUERIES = [
        "healthcare AI implementation EHR integration FHIR clinical workflow",
        "ambient AI clinical implementation FHIR EHR model monitoring",
        "hospital AI deployment workflow integration Epic FHIR",
        "clinical AI model monitoring drift EHR implementation",
    ]

    def __init__(self):
        self.news = GoogleNewsSignalClient()

    def fetch_implementation_signals(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for query in self.QUERIES:
            try:
                items.extend(self.news.fetch_query("implementation", query, limit=4))
            except Exception as exc:
                logger.warning("Implementation query failed for '{}': {}", query, exc)
        logger.info("Implementation: fetched {} signals", len(items))
        return self._dedupe(items)

    def _dedupe(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen = set()
        unique = []
        for item in items:
            key = item["id"]
            if key in seen:
                continue
            seen.add(key)
            item["implementation_tags"] = self._implementation_tags(item)
            unique.append(item)
        return unique

    def _implementation_tags(self, item: dict[str, Any]) -> list[str]:
        text = f"{item.get('title', '')} {item.get('summary', '')}".lower()
        tags = []
        for label, terms in {
            "FHIR/EHR": ["fhir", "ehr", "epic", "cerner", "hl7"],
            "Model Monitoring": ["monitoring", "drift", "dashboard", "accuracy"],
            "Workflow Integration": ["workflow", "deployment", "implementation", "clinical practice"],
            "Governance": ["governance", "audit", "oversight", "trustworthy"],
        }.items():
            if any(term in text for term in terms):
                tags.append(label)
        return tags


class ReimbursementWatchClient:
    """Tracks reimbursement and billing blockers around healthcare AI adoption."""

    QUERIES = [
        "site:cms.gov artificial intelligence reimbursement CPT code healthcare AI",
        "CMS physician fee schedule artificial intelligence medical device reimbursement",
        "AI radiology reimbursement CPT code Medicare",
        "digital health AI billing code reimbursement payer policy",
        "state Medicaid artificial intelligence healthcare coverage policy",
    ]

    def __init__(self):
        self.news = GoogleNewsSignalClient()

    def fetch_reimbursement_signals(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for query in self.QUERIES:
            try:
                items.extend(self.news.fetch_query("reimbursement", query, limit=4))
            except Exception as exc:
                logger.warning("Reimbursement query failed for '{}': {}", query, exc)
        for item in items:
            item["reimbursement_tags"] = self._reimbursement_tags(item)
        logger.info("Reimbursement: fetched {} signals", len(items))
        return self._dedupe(items)

    def _reimbursement_tags(self, item: dict[str, Any]) -> list[str]:
        text = f"{item.get('title', '')} {item.get('summary', '')}".lower()
        tags = []
        for label, terms in {
            "CMS": ["cms", "medicare", "physician fee schedule"],
            "Billing Code": ["cpt", "hcpcs", "billing code", "code"],
            "Payer Policy": ["payer", "coverage", "reimbursement", "payment"],
            "State/Commercial": ["state", "commercial", "medicaid"],
        }.items():
            if any(term in text for term in terms):
                tags.append(label)
        return tags

    def _dedupe(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen = set()
        unique = []
        for item in items:
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            unique.append(item)
        return unique


class EvidenceCornerClient:
    """Fetches peer-reviewed clinical AI evidence from PubMed."""

    ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
    QUERIES = [
        '(artificial intelligence OR machine learning) AND (clinical validation OR prospective OR randomized OR external validation) AND healthcare',
        '(artificial intelligence OR machine learning) AND (bias OR fairness OR safety) AND clinical',
        '(medical imaging artificial intelligence) AND (validation OR prospective OR multicenter)',
    ]

    def _get_json(self, client: httpx.Client, url: str, params: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(3):
            resp = client.get(url, params={**params, "tool": "AccioAI"})
            if resp.status_code == 429 and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            resp.raise_for_status()
            return resp.json()
        return {}

    def fetch_evidence_signals(self, retmax_per_query: int = 5) -> list[dict[str, Any]]:
        ids: list[str] = []
        id_to_query: dict[str, str] = {}
        with httpx.Client(timeout=30) as client:
            for query in self.QUERIES:
                try:
                    params = {
                        "db": "pubmed",
                        "term": f"({query}) AND 2024:2026[pdat]",
                        "retmode": "json",
                        "retmax": retmax_per_query,
                        "sort": "pub date",
                    }
                    found = self._get_json(client, self.ESEARCH_URL, params).get("esearchresult", {}).get("idlist", [])
                    for pmid in found:
                        if pmid not in ids:
                            ids.append(pmid)
                            id_to_query[pmid] = query
                    time.sleep(0.4)
                except Exception as exc:
                    logger.warning("PubMed search failed for '{}': {}", query, exc)

            if not ids:
                return []

            try:
                data = self._get_json(
                    client,
                    self.ESUMMARY_URL,
                    {"db": "pubmed", "id": ",".join(ids[:20]), "retmode": "json"},
                ).get("result", {})
            except Exception as exc:
                logger.warning("PubMed summary failed: {}", exc)
                return []

        results = []
        for pmid in data.get("uids", []):
            item = data.get(pmid, {})
            title = str(item.get("title") or "").rstrip(".")
            if not title:
                continue
            pubdate = item.get("epubdate") or item.get("pubdate") or ""
            journal = item.get("source") or "PubMed"
            results.append({
                "id": f"evidence_{pmid}",
                "source": "evidence",
                "title": title,
                "summary": f"{journal}. Published {pubdate}. Evidence signal from peer-reviewed clinical AI literature.",
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                "pmid": pmid,
                "published": pubdate,
                "matched_query": id_to_query.get(pmid, ""),
                "evidence_grade": self._evidence_grade(title),
                "bias_flags": self._bias_flags(title),
                "raw_data": item,
            })

        logger.info("Evidence Corner: fetched {} PubMed signals", len(results))
        return results

    def _evidence_grade(self, title: str) -> str:
        text = title.lower()
        if any(term in text for term in ["randomized", "prospective", "multicenter"]):
            return "strong"
        if any(term in text for term in ["external validation", "validation", "cohort"]):
            return "moderate"
        return "early"

    def _bias_flags(self, title: str) -> list[str]:
        text = title.lower()
        flags = []
        if "retrospective" in text:
            flags.append("retrospective")
        if "single" in text and "center" in text:
            flags.append("single-center")
        if "bias" in text or "fairness" in text:
            flags.append("bias/fairness focus")
        return flags


class ClinicalTrialsAIClient:
    """Tracks clinical trial validation and result-status signals."""

    BASE_URL = "https://clinicaltrials.gov/api/v2/studies"
    QUERIES = [
        "artificial intelligence healthcare",
        "machine learning clinical decision support",
        "AI radiology diagnostic",
        "ambient artificial intelligence clinical documentation",
    ]

    def fetch_trial_signals(self, page_size: int = 5) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        with httpx.Client(timeout=30) as client:
            for query in self.QUERIES:
                try:
                    resp = client.get(
                        self.BASE_URL,
                        params={"query.term": query, "pageSize": page_size, "format": "json"},
                    )
                    resp.raise_for_status()
                    for study in resp.json().get("studies", []):
                        formatted = self._format_study(study, query)
                        if formatted:
                            items.append(formatted)
                except Exception as exc:
                    logger.warning("ClinicalTrials.gov query failed for '{}': {}", query, exc)

        unique = {}
        for item in items:
            unique[item["id"]] = item
        results = list(unique.values())
        logger.info("ClinicalTrials.gov: fetched {} AI trial signals", len(results))
        return results

    def _format_study(self, study: dict[str, Any], query: str) -> dict[str, Any] | None:
        protocol = study.get("protocolSection", {})
        identification = protocol.get("identificationModule", {})
        status = protocol.get("statusModule", {})
        sponsor = protocol.get("sponsorCollaboratorsModule", {})
        design = protocol.get("designModule", {})
        conditions = protocol.get("conditionsModule", {})

        nct_id = identification.get("nctId")
        title = identification.get("briefTitle") or identification.get("officialTitle")
        if not nct_id or not title:
            return None

        overall_status = status.get("overallStatus", "UNKNOWN")
        has_results = bool(study.get("hasResults") or status.get("resultsFirstSubmitDateStruct"))
        lead_sponsor = sponsor.get("leadSponsor", {}).get("name", "Unknown sponsor")
        phases = design.get("phases", [])
        condition_names = conditions.get("conditions", [])

        return {
            "id": f"clinical_trials_{nct_id}",
            "source": "clinical_trials",
            "title": f"Clinical trial: {title}",
            "summary": f"{lead_sponsor} is running a {overall_status.lower()} AI-related clinical study. Conditions: {', '.join(condition_names[:3]) or 'not listed'}. Results posted: {'yes' if has_results else 'no'}.",
            "url": f"https://clinicaltrials.gov/study/{nct_id}",
            "nct_id": nct_id,
            "trial_status": overall_status,
            "has_results": has_results,
            "phase": phases,
            "published": status.get("studyFirstSubmitDate") or status.get("lastUpdateSubmitDate") or "",
            "matched_query": query,
            "raw_data": study,
        }


class InProductionFollowupClient:
    """Finds post-launch outcome and deployment follow-up signals."""

    QUERIES = [
        "healthcare AI deployment outcomes hospital 12 months",
        "clinical AI implementation results real world deployment",
        "ambient AI deployment outcomes documentation burden health system",
        "radiology AI deployment outcomes hospital workflow",
    ]

    def __init__(self):
        self.news = GoogleNewsSignalClient()

    def fetch_followup_signals(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for query in [*production_followup_queries(), *self.QUERIES]:
            try:
                items.extend(self.news.fetch_query("in_production", query, limit=4))
            except Exception as exc:
                logger.warning("In-production query failed for '{}': {}", query, exc)
        logger.info("In Production: fetched {} follow-up signals", len(items))
        return self._dedupe(items)

    def _dedupe(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        seen = set()
        unique = []
        for item in items:
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            item["followup_type"] = self._followup_type(item)
            unique.append(item)
        return unique

    def _followup_type(self, item: dict[str, Any]) -> str:
        text = f"{item.get('title', '')} {item.get('summary', '')}".lower()
        if any(term in text for term in ["outcome", "results", "reduced", "improved"]):
            return "outcome_data"
        if any(term in text for term in ["deployment", "implementation", "rollout"]):
            return "deployment_followup"
        return "followup_watch"
