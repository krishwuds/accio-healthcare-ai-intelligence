"""Data aggregator — single interface to all data sources."""
from loguru import logger

from data_sources.arxiv_client import ArxivClient
from data_sources.patents_client import PatentsClient
from data_sources.regulatory_clients import FDAClient, WHOClient
from data_sources.market_clients import JobBoardsClient, EarningsScraperClient, FundingNewsClient
from data_sources.intelligence_clients import (
    ClinicalTrialsAIClient,
    EvidenceCornerClient,
    ImplementationBriefClient,
    InProductionFollowupClient,
    ReimbursementWatchClient,
)


class DataAggregator:
    """Collects signals from all data sources into a unified list."""

    def __init__(self, days_back: int = 7):
        self.arxiv = ArxivClient(days_back=days_back)
        self.patents = PatentsClient(days_back=days_back * 4)
        self.fda = FDAClient(days_back=days_back * 4)
        self.who = WHOClient()
        self.jobs = JobBoardsClient()
        self.earnings = EarningsScraperClient()
        self.funding = FundingNewsClient()
        self.implementation = ImplementationBriefClient()
        self.reimbursement = ReimbursementWatchClient()
        self.evidence = EvidenceCornerClient()
        self.clinical_trials = ClinicalTrialsAIClient()
        self.in_production = InProductionFollowupClient()

    def collect_all(self, sources: list[str] | None = None) -> list[dict]:
        """Collect signals from all (or selected) sources."""
        allowed = sources or [
            "arxiv",
            "patents",
            "fda",
            "who",
            "funding",
            "jobs",
            "earnings",
            "implementation",
            "reimbursement",
            "evidence",
            "clinical_trials",
            "in_production",
        ]
        all_signals = []

        source_map = {
            "arxiv": lambda: self.arxiv.fetch_papers(),
            "patents": lambda: self.patents.fetch_patents(),
            "fda": lambda: self.fda.fetch_clearances(),
            "who": lambda: self.who.fetch_indicators(),
            "funding": lambda: self.funding.fetch_funding_news(),
            "jobs": lambda: self.jobs.fetch_jobs(),
            "earnings": lambda: self.earnings.fetch_transcripts(),
            "implementation": lambda: self.implementation.fetch_implementation_signals(),
            "reimbursement": lambda: self.reimbursement.fetch_reimbursement_signals(),
            "evidence": lambda: self.evidence.fetch_evidence_signals(),
            "clinical_trials": lambda: self.clinical_trials.fetch_trial_signals(),
            "in_production": lambda: self.in_production.fetch_followup_signals(),
        }

        for name, fetcher in source_map.items():
            if name in allowed:
                try:
                    results = fetcher()
                    all_signals.extend(results)
                    logger.info(f"Collected {len(results)} signals from {name}")
                except Exception as e:
                    logger.error(f"Failed to collect from {name}: {e}")

        logger.info(f"Total signals collected: {len(all_signals)}")
        return all_signals
    
