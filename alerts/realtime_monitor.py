"""Real-time alert system for time-sensitive signals.

Monitors FDA clearances, major funding, and patent spikes.
Sends alerts via email within hours of detection.
"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timezone
from loguru import logger

from config.settings import settings
from config.database import SessionLocal, AlertRule


class AlertMonitor:
    """Monitors signals and fires alerts for high-priority events."""

    # Default alert rules
    DEFAULT_RULES = [
        {
            "name": "FDA AI Clearance",
            "source": "fda",
            "keywords": ["510(k)", "PMA", "De Novo", "clearance", "approval"],
            "min_confidence": 0.8,
        },
        {
            "name": "Major Funding Round",
            "source": "earnings",
            "keywords": ["series B", "series C", "IPO", "acquisition", "$100M"],
            "min_confidence": 0.7,
        },
        {
            "name": "Patent Spike",
            "source": "patents",
            "keywords": ["granted", "filed", "provisional"],
            "min_confidence": 0.6,
        },
    ]

    def __init__(self):
        self.smtp_configured = bool(settings.smtp_user and settings.smtp_password)

    def check_signals(self, signals: list[dict]) -> list[dict]:
        """Check signals against alert rules and return matches."""
        db = SessionLocal()
        try:
            rules = db.query(AlertRule).filter(AlertRule.is_active == True).all()
            if not rules:
                rules = self._init_default_rules(db)
        finally:
            db.close()

        alerts = []
        for signal in signals:
            for rule in rules:
                if self._matches_rule(signal, rule):
                    alerts.append({
                        "signal": signal,
                        "rule_name": rule.name if hasattr(rule, "name") else rule["name"],
                        "triggered_at": datetime.now(timezone.utc).isoformat(),
                    })

        if alerts:
            logger.info(f"Alerts: {len(alerts)} signals matched alert rules")
            self._send_alerts(alerts)

        return alerts

    def _matches_rule(self, signal: dict, rule) -> bool:
        """Check if a signal matches an alert rule."""
        rule_source = rule.source if hasattr(rule, "source") else rule.get("source", "")
        rule_keywords = rule.keywords if hasattr(rule, "keywords") else rule.get("keywords", [])

        if rule_source and signal.get("source") != rule_source:
            return False

        text = f"{signal.get('title', '')} {signal.get('summary', '')}".lower()
        return any(kw.lower() in text for kw in rule_keywords)

    def _init_default_rules(self, db) -> list[dict]:
        """Initialize default alert rules in database."""
        for rule_data in self.DEFAULT_RULES:
            rule = AlertRule(
                name=rule_data["name"],
                source=rule_data["source"],
                keywords=rule_data["keywords"],
                min_confidence=rule_data["min_confidence"],
            )
            db.add(rule)
        db.commit()
        return self.DEFAULT_RULES

    def _send_alerts(self, alerts: list[dict]):
        """Send alert emails."""
        if not self.smtp_configured:
            logger.warning("SMTP not configured — printing alerts to console")
            for alert in alerts:
                logger.info(f"🚨 ALERT [{alert['rule_name']}]: {alert['signal']['title']}")
            return

        recipients = [r.strip() for r in settings.alert_recipients.split(",") if r.strip()]
        if not recipients:
            return

        for alert in alerts:
            subject = f"🚨 Accio Alert: {alert['rule_name']}"
            body = self._format_alert_email(alert)
            self._send_email(subject, body, recipients)

    def _format_alert_email(self, alert: dict) -> str:
        """Format an alert as HTML email."""
        signal = alert["signal"]
        return f"""
        <h2>🚨 {alert['rule_name']}</h2>
        <h3>{signal.get('title', 'Untitled')}</h3>
        <p>{signal.get('summary', 'No summary available.')}</p>
        <p><strong>Source:</strong> {signal.get('source', 'unknown')}</p>
        <p><a href="{signal.get('url', '#')}">View Source →</a></p>
        <hr>
        <p style="color: #666; font-size: 12px;">
            Triggered at {alert['triggered_at']} by Accio Alert Monitor
        </p>
        """

    def _send_email(self, subject: str, html_body: str, recipients: list[str]):
        """Send an email via SMTP."""
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = settings.smtp_user
            msg["To"] = ", ".join(recipients)
            msg.attach(MIMEText(html_body, "html"))

            with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_password)
                server.sendmail(settings.smtp_user, recipients, msg.as_string())

            logger.info(f"Alert email sent: {subject}")
        except Exception as e:
            logger.error(f"Failed to send alert email: {e}")
