"""Confidence scoring and self-improving feedback loop.

Confidence Scorer: Tags each claim with a reliability score.
Feedback Loop: Logs human corrections and builds improvement context.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from loguru import logger

from config.settings import settings
from config.database import SessionLocal, FeedbackLog


class ConfidenceScorer:
    """Parses and validates confidence scores from agent output."""

    def extract_scores(self, newsletter_content: str) -> list[dict]:
        """Extract confidence scores from newsletter markdown."""
        # Pattern: [Source: URL | Confidence: X%]
        pattern = r'\[Source:\s*(.*?)\s*\|\s*Confidence:\s*(\d+)%\]'
        matches = re.findall(pattern, newsletter_content)

        scores = []
        for url, conf in matches:
            score = int(conf) / 100.0
            scores.append({
                "url": url.strip(),
                "confidence": score,
                "flagged": score < settings.confidence_threshold,
            })

        flagged_count = sum(1 for s in scores if s["flagged"])
        logger.info(f"Confidence: {len(scores)} claims scored, {flagged_count} flagged for review")
        return scores

    def highlight_low_confidence(self, content: str) -> str:
        """Add visual markers to low-confidence claims for the reviewer."""
        pattern = r'\[Source:\s*(.*?)\s*\|\s*Confidence:\s*(\d+)%\]'

        def replacer(match):
            url = match.group(1)
            conf = int(match.group(2))
            if conf < settings.confidence_threshold * 100:
                return f"⚠️ **[LOW CONFIDENCE: {conf}%]** [Source: {url}]"
            return f"✅ [{conf}%] [Source: {url}]"

        return re.sub(pattern, replacer, content)


class FeedbackLoop:
    """Tracks human corrections and builds context for agent improvement."""

    def __init__(self):
        self.feedback_file = settings.feedback_dir / "corrections.jsonl"

    def log_correction(
        self,
        signal_id: str,
        error_type: str,
        original_text: str,
        corrected_text: str,
        agent_name: str,
    ):
        """Log a human correction."""
        entry = {
            "signal_id": signal_id,
            "error_type": error_type,
            "original_text": original_text,
            "corrected_text": corrected_text,
            "agent_name": agent_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Save to file
        with open(self.feedback_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

        # Save to database
        db = SessionLocal()
        try:
            log = FeedbackLog(
                signal_id=signal_id,
                error_type=error_type,
                original_text=original_text,
                corrected_text=corrected_text,
                agent_name=agent_name,
            )
            db.add(log)
            db.commit()
        finally:
            db.close()

        logger.info(f"Feedback logged: {error_type} error by {agent_name}")

    def get_improvement_context(self, limit: int = 20) -> str:
        """Build a context string from recent corrections for agent prompts."""
        if not self.feedback_file.exists():
            return ""

        corrections = []
        with open(self.feedback_file) as f:
            for line in f:
                if line.strip():
                    corrections.append(json.loads(line))

        # Get the most recent corrections
        recent = corrections[-limit:]
        if not recent:
            return ""

        # Group by error type
        by_type = {}
        for c in recent:
            etype = c["error_type"]
            if etype not in by_type:
                by_type[etype] = []
            by_type[etype].append(c)

        # Build context string
        lines = ["PAST CORRECTIONS (learn from these mistakes):"]
        for etype, items in by_type.items():
            lines.append(f"\n## {etype.upper()} errors ({len(items)} occurrences):")
            for item in items[-3]:  # Show last 3 per type
                lines.append(f"- Agent: {item['agent_name']}")
                lines.append(f"  Wrong: {item['original_text'][:200]}")
                lines.append(f"  Fixed: {item['corrected_text'][:200]}")

        return "\n".join(lines)

    def get_error_stats(self) -> dict:
        """Get statistics on error patterns."""
        if not self.feedback_file.exists():
            return {"total": 0, "by_type": {}, "by_agent": {}}

        corrections = []
        with open(self.feedback_file) as f:
            for line in f:
                if line.strip():
                    corrections.append(json.loads(line))

        by_type = {}
        by_agent = {}
        for c in corrections:
            etype = c["error_type"]
            agent = c["agent_name"]
            by_type[etype] = by_type.get(etype, 0) + 1
            by_agent[agent] = by_agent.get(agent, 0) + 1

        return {
            "total": len(corrections),
            "by_type": by_type,
            "by_agent": by_agent,
        }
