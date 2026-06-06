"""Pipeline orchestrator — ties all Accio components together."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from loguru import logger

from config.settings import settings
from config.database import init_db, SessionLocal, Newsletter, Signal
from data_sources.aggregator import DataAggregator
from agents.crew import AccioCrew
from pipeline.confidence_scorer import ConfidenceScorer, FeedbackLoop
from pipeline.production_tracker import update_production_watchlist
from pipeline.signal_processor import rank_signals
from pipeline.source_verifier import SourceVerifier
from pipeline.prediction_scoreboard import save_predictions_from_content
from publishing.beehiiv_client import BeehiivClient
from publishing.social_distributor import SocialDistributor
from alerts.realtime_monitor import AlertMonitor
from knowledge_graph.graph_manager import KnowledgeGraphManager


class Orchestrator:
    """Central orchestrator for the Accio pipeline."""

    def __init__(self):
        init_db()
        self.aggregator = DataAggregator()
        self.crew = AccioCrew()
        self.scorer = ConfidenceScorer()
        self.feedback = FeedbackLoop()
        self.verifier = SourceVerifier()
        self.beehiiv = BeehiivClient()
        self.social = SocialDistributor()
        self.alerts = AlertMonitor()
        self.kg = KnowledgeGraphManager()

    def _save_signals_to_db(self, signals: list[dict]) -> list[str]:
        ids: list[str] = []
        db = SessionLocal()
        try:
            for item in signals:
                sid = str(item.get("signal_id") or item.get("id"))
                if not sid:
                    continue
                ids.append(sid)
                existing = db.get(Signal, sid)
                payload = {
                    "source": str(item.get("source", "unknown")),
                    "title": str(item.get("title", "Untitled signal"))[:500],
                    "summary": item.get("summary") or item.get("abstract") or item.get("description"),
                    "raw_data": item,
                    "url": item.get("url"),
                    "confidence_score": float(item.get("quality_score", 0.0)),
                    "tags": item.get("tags", []),
                }
                if existing:
                    for key, value in payload.items():
                        setattr(existing, key, value)
                else:
                    db.add(Signal(id=sid, **payload))
            db.commit()
            return ids
        finally:
            db.close()

    def _save_newsletter_to_db(self, issue_type: str, title: str, content: str, signal_ids: list[str]) -> str:
        newsletter_id = f"{issue_type}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
        db = SessionLocal()
        try:
            db.add(Newsletter(
                id=newsletter_id,
                issue_type=issue_type,
                title=title,
                content_markdown=content,
                signal_ids=signal_ids,
                status="review",
            ))
            db.commit()
            return newsletter_id
        finally:
            db.close()

    def run_newsletter(self, issue_type: str = "weekly_brief"):
        """Run the full newsletter pipeline."""
        run_started = time.perf_counter()
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        logger.info("=== Starting {} pipeline ===", issue_type)

        source_timings: dict[str, float] = {}
        collect_start = time.perf_counter()
        signals = self.aggregator.collect_all()
        source_timings["collect_all_seconds"] = round(time.perf_counter() - collect_start, 2)

        if not signals:
            logger.warning("No signals collected — check data source connections")
            return None

        raw_path = settings.data_dir / f"raw_signals_{timestamp}.json"
        raw_path.write_text(json.dumps(signals, indent=2, default=str), encoding="utf-8")

        ranked_signals = rank_signals(signals)
        signal_ids = self._save_signals_to_db(ranked_signals)
        production_watchlist = update_production_watchlist(ranked_signals)
        ranked_path = settings.data_dir / f"ranked_signals_{timestamp}.json"
        ranked_path.write_text(json.dumps(ranked_signals, indent=2, default=str), encoding="utf-8")

        feedback_context = self.feedback.get_improvement_context()

        llm_start = time.perf_counter()
        crew_map = {
            "weekly_brief": self.crew.run_weekly_brief,
            "midweek_signal": self.crew.run_midweek_signal,
            "weekend_read": self.crew.run_weekend_read,
        }
        runner = crew_map.get(issue_type, self.crew.run_weekly_brief)
        result = runner(ranked_signals, feedback_context=feedback_context)
        source_timings["agent_crew_seconds"] = round(time.perf_counter() - llm_start, 2)

        content = result.get("content", "")
        highlighted_content = self.scorer.highlight_low_confidence(content)
        scores = self.scorer.extract_scores(content)
        verification_findings = self.verifier.verify_content(content)
        verification_summary = self.verifier.summarize(verification_findings)
        prediction_ids = save_predictions_from_content(content)

        draft_path = settings.output_dir / f"draft_{issue_type}_{timestamp}.md"
        draft_path.write_text(highlighted_content, encoding="utf-8")
        title = content.split("\n")[0].strip("# ").strip() or f"Accio {issue_type} {timestamp}"
        newsletter_id = self._save_newsletter_to_db(issue_type, title, highlighted_content, signal_ids)

        self.kg.ingest_signals(ranked_signals)
        alert_results = self.alerts.check_signals(ranked_signals)

        total_seconds = round(time.perf_counter() - run_started, 2)
        meta = {
            "pipeline_run_id": timestamp,
            "newsletter_id": newsletter_id,
            "issue_type": issue_type,
            "timestamp": timestamp,
            "signals_collected": len(signals),
            "signals_ranked": len(ranked_signals),
            "confidence_scores": scores,
            "flagged_claims": sum(1 for s in scores if s["flagged"]),
            "source_verification": verification_summary,
            "source_verification_findings": verification_findings,
            "predictions_added": prediction_ids,
            "alerts_triggered": len(alert_results),
            "production_watchlist_size": len(production_watchlist),
            "timings": source_timings,
            "total_seconds": total_seconds,
            "draft_path": str(draft_path),
        }
        meta_path = settings.output_dir / f"meta_{issue_type}_{timestamp}.json"
        meta_path.write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")

        logger.info("=== Pipeline complete in {}s ===", total_seconds)
        logger.info("Draft saved to: {}", draft_path)
        logger.info("Verification: {}", verification_summary)
        logger.info("Predictions added: {}", len(prediction_ids))
        return {"draft_path": str(draft_path), "meta_path": str(meta_path), **meta, "alerts": alert_results}

    def run_alert_check(self):
        logger.info("Running alert check...")
        signals = rank_signals(self.aggregator.collect_all(sources=["fda", "patents"]))
        if signals:
            alerts = self.alerts.check_signals(signals)
            logger.info("Alert check: {} alerts from {} signals", len(alerts), len(signals))
            return alerts
        return []

    def run_knowledge_graph_update(self):
        logger.info("Running knowledge graph update...")
        signals = rank_signals(self.aggregator.collect_all())
        self.kg.ingest_signals(signals)
        stats = self.kg.get_stats()
        logger.info("Knowledge graph: {} entities, {} edges", stats['total_entities'], stats['total_edges'])
        return stats

    def publish_approved(self, draft_path: str):
        content = Path(draft_path).read_text(encoding="utf-8")
        verification = self.verifier.summarize(self.verifier.verify_content(content))
        if verification["fail"] > 0:
            return {"error": "Source verification failed. Fix failed source tags before publishing.", "verification": verification}

        title = content.split("\n")[0].strip("# ").strip()
        result = self.beehiiv.create_draft(title, content)
        if result:
            post_id = result.get("id", "")
            social_dir = settings.output_dir / "social"
            social_dir.mkdir(exist_ok=True)
            (social_dir / "linkedin.json").write_text(json.dumps(self.social.transform_for_linkedin(content, title), indent=2), encoding="utf-8")
            (social_dir / "twitter.json").write_text(json.dumps(self.social.transform_for_twitter(content, title), indent=2), encoding="utf-8")
            (social_dir / "reddit.json").write_text(json.dumps(self.social.get_reddit_topics(content), indent=2), encoding="utf-8")
            return {"beehiiv_post_id": post_id, "social_content_saved": True, "verification": verification}
        return {"error": "Failed to publish to Beehiiv", "verification": verification}
