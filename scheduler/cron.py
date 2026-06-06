"""Scheduler for automated pipeline execution.

Runs the pipeline on a 3x/week cadence:
- Monday: Weekly Intelligence Brief
- Wednesday: Midweek Signal
- Friday: Weekend Read
- Continuous: Real-time alert monitoring
"""
import schedule
import time
from datetime import datetime
from loguru import logger

from config.settings import settings


class PipelineScheduler:
    """Schedules and runs pipeline tasks."""

    def __init__(self, orchestrator):
        self.orchestrator = orchestrator

    def setup_schedule(self):
        """Configure the weekly schedule."""
        # Monday — Weekly Intelligence Brief
        schedule.every().monday.at("06:00").do(
            self._run_task, "weekly_brief"
        )

        # Wednesday — Midweek Signal
        schedule.every().wednesday.at("06:00").do(
            self._run_task, "midweek_signal"
        )

        # Friday — Weekend Read
        schedule.every().friday.at("06:00").do(
            self._run_task, "weekend_read"
        )

        # Every 6 hours — Real-time alert check
        schedule.every(6).hours.do(
            self._run_task, "alert_check"
        )

        # Weekly — Knowledge graph update
        schedule.every().sunday.at("22:00").do(
            self._run_task, "knowledge_graph_update"
        )

        logger.info("Schedule configured:")
        logger.info("  Monday 06:00 — Weekly Brief")
        logger.info("  Wednesday 06:00 — Midweek Signal")
        logger.info("  Friday 06:00 — Weekend Read")
        logger.info("  Every 6h — Alert check")
        logger.info("  Sunday 22:00 — Knowledge graph update")

    def _run_task(self, task_name: str):
        """Run a scheduled task with error handling."""
        logger.info(f"Scheduler: running {task_name}")
        try:
            if task_name == "weekly_brief":
                self.orchestrator.run_newsletter("weekly_brief")
            elif task_name == "midweek_signal":
                self.orchestrator.run_newsletter("midweek_signal")
            elif task_name == "weekend_read":
                self.orchestrator.run_newsletter("weekend_read")
            elif task_name == "alert_check":
                self.orchestrator.run_alert_check()
            elif task_name == "knowledge_graph_update":
                self.orchestrator.run_knowledge_graph_update()
            logger.info(f"Scheduler: {task_name} completed")
        except Exception as e:
            logger.error(f"Scheduler: {task_name} failed — {e}")

    def run_forever(self):
        """Run the scheduler loop."""
        self.setup_schedule()
        logger.info("Scheduler running. Press Ctrl+C to stop.")
        while True:
            schedule.run_pending()
            time.sleep(60)
