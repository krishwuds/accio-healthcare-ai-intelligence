"""FDA clearance and WHO global health data clients.

FDA: Tracks AI/ML-relevant device clearances (510k, PMA).
WHO: Global health governance and digital-health indicators.
Both are free, no API key needed.
"""
import hashlib
import httpx
from datetime import datetime, timedelta, timezone
from loguru import logger


class FDAClient:
    """Fetches FDA medical device clearances via openFDA API."""

    BASE_URL = "https://api.fda.gov/device"

    AI_KEYWORDS = [
        "artificial intelligence",
        "machine learning",
        "deep learning",
        "computer aided",
        "computer-aided",
        "cad",
        "algorithm",
        "neural network",
        "automated",
        "detection",
        "diagnosis",
        "diagnostic",
        "radiology",
        "imaging",
        "clinical",
        "decision support",
        "software",
        "system",
    ]

    CLINICAL_AI_TERMS = [
        "software",
        "algorithm",
        "artificial intelligence",
        "machine learning",
        "deep learning",
        "computer aided",
        "computer-aided",
        "cad",
        "automated",
        "detection",
        "diagnosis",
        "diagnostic",
        "decision support",
        "image processing",
        "imaging",
        "radiology",
        "ultrasound",
        "mri",
        "ct",
        "ecg",
        "ekg",
        "monitoring system",
        "clinical decision",
        "intelligent",
        "cloud",
        "workflow",
    ]

    EXCLUDE_TERMS = [
        "needle",
        "needles",
        "syringe",
        "syringes",
        "hypodermic",
        "catheter",
        "tube",
        "tubing",
        "vacutainer",
        "blood collection",
        "testosterone",
        "glove",
        "gown",
        "mask",
        "drape",
        "reagent",
        "assay",
        "calibrator",
        "control",
        "single use",
        "sterile",
        "safety-lok",
        "specimen",
        "swab",
    ]

    HARDWARE_DEPRIORITIZE_TERMS = [
        "array",
        "coil",
        "panel",
        "detector",
        "accessory",
        "tray",
        "holder",
    ]

    def __init__(self, days_back: int = 90):
        self.days_back = days_back

    def fetch_clearances(self) -> list[dict]:
        """Fetch recent FDA device clearances related to clinical AI/digital health."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.days_back)
        date_str = cutoff.strftime("%Y%m%d")
        all_results = []

        try:
            params = {
                "search": f"decision_date:[{date_str} TO *]",
                "limit": 100,
                "sort": "decision_date:desc",
            }
            with httpx.Client(timeout=30) as client:
                resp = client.get(f"{self.BASE_URL}/510k.json", params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data.get("results", []):
                        if self._is_ai_related(item):
                            all_results.append(self._format_510k(item))

            params_pma = {
                "search": f"decision_date:[{date_str} TO *]",
                "limit": 50,
                "sort": "decision_date:desc",
            }
            with httpx.Client(timeout=30) as client:
                resp = client.get(f"{self.BASE_URL}/pma.json", params=params_pma)
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data.get("results", []):
                        if self._is_ai_related(item):
                            all_results.append(self._format_pma(item))

        except Exception as e:
            logger.warning(f"FDA fetch failed: {e}")

        logger.info(f"FDA: fetched {len(all_results)} AI-related clearances")
        return all_results

    def _item_text(self, item: dict) -> str:
        return " ".join(
            str(item.get(key, ""))
            for key in (
                "device_name",
                "trade_name",
                "generic_name",
                "advisory_committee_description",
                "statement_or_summary",
                "product_code",
            )
        ).lower()

    def _is_ai_related(self, item: dict) -> bool:
        """Keep FDA device signals that are clinically/digitally meaningful."""
        text = self._item_text(item)

        if not text.strip():
            return False

        if any(term in text for term in self.EXCLUDE_TERMS):
            return False

        committee = str(item.get("advisory_committee_description", "")).lower()
        high_value_committee = any(
            term in committee
            for term in (
                "radiology",
                "cardiovascular",
                "neurology",
                "pathology",
                "ophthalmic",
                "clinical chemistry",
            )
        )

        score = 0
        for term in self.CLINICAL_AI_TERMS:
            if term in text:
                if term in {
                    "artificial intelligence",
                    "machine learning",
                    "deep learning",
                    "algorithm",
                    "software",
                    "decision support",
                    "clinical decision",
                    "intelligent",
                    "cloud",
                    "workflow",
                }:
                    score += 3
                elif term in {
                    "radiology",
                    "imaging",
                    "ultrasound",
                    "mri",
                    "ct",
                    "ecg",
                    "ekg",
                    "image processing",
                }:
                    score += 2
                else:
                    score += 1

        if high_value_committee:
            score += 2

        if any(term in text for term in self.HARDWARE_DEPRIORITIZE_TERMS):
            score -= 2

        if score >= 3:
            return True

        workflow_terms = (
            "system",
            "monitor",
            "analyzer",
            "imaging",
            "diagnostic",
            "software",
            "display",
            "workstation",
        )
        return high_value_committee and any(term in text for term in workflow_terms)

    def _format_510k(self, item: dict) -> dict:
        return {
            "id": f"fda_{hashlib.md5(item.get('k_number', '').encode()).hexdigest()[:12]}",
            "source": "fda",
            "title": f"FDA 510(k): {item.get('device_name', 'Unknown')}",
            "summary": f"{item.get('applicant', '')} received 510(k) clearance for {item.get('device_name', '')}. Advisory committee: {item.get('advisory_committee_description', '')}",
            "url": f"https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?ID={item.get('k_number', '')}",
            "clearance_type": "510k",
            "k_number": item.get("k_number", ""),
            "applicant": item.get("applicant", ""),
            "decision_date": item.get("decision_date", ""),
            "matched_query": "fda_clearance",
            "quality_note": "Filtered FDA clinical/software/imaging signal",
            "raw_data": item,
        }

    def _format_pma(self, item: dict) -> dict:
        return {
            "id": f"fda_{hashlib.md5(item.get('pma_number', '').encode()).hexdigest()[:12]}",
            "source": "fda",
            "title": f"FDA PMA: {item.get('trade_name', 'Unknown')}",
            "summary": f"{item.get('applicant', '')} received PMA approval for {item.get('trade_name', '')}.",
            "url": f"https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma.cfm?id={item.get('pma_number', '')}",
            "clearance_type": "pma",
            "pma_number": item.get("pma_number", ""),
            "applicant": item.get("applicant", ""),
            "decision_date": item.get("decision_date", ""),
            "matched_query": "fda_approval",
            "quality_note": "Filtered FDA clinical/software/imaging signal",
            "raw_data": item,
        }


class WHOClient:
    """Fetches WHO Global Health Observatory data on digital health."""

    BASE_URL = "https://ghoapi.azureedge.net/api"

    def fetch_indicators(self) -> list[dict]:
        """Fetch relevant WHO health technology indicators."""
        results = []
        try:
            with httpx.Client(timeout=30) as client:
                resp = client.get(
                    f"{self.BASE_URL}/Indicator",
                    params={"$filter": "contains(IndicatorName,'digital') or contains(IndicatorName,'technology')"},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data.get("value", [])[:20]:
                        results.append(
                            {
                                "id": f"who_{hashlib.md5(item.get('IndicatorCode', '').encode()).hexdigest()[:12]}",
                                "source": "who",
                                "title": f"WHO: {item.get('IndicatorName', '')}",
                                "summary": item.get("IndicatorName", ""),
                                "url": f"https://www.who.int/data/gho/data/indicators/indicator-details/GHO/{item.get('IndicatorCode', '')}",
                                "matched_query": "who_health_tech",
                                "raw_data": item,
                            }
                        )
        except Exception as e:
            logger.warning(f"WHO fetch failed: {e}")

        logger.info(f"WHO: fetched {len(results)} indicators")
        return results
