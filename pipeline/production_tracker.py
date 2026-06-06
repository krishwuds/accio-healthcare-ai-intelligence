"""Track deployed healthcare AI announcements for later outcome follow-up."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from config.settings import settings


DEPLOYMENT_TERMS = {
    "deploy",
    "deployment",
    "implemented",
    "implementation",
    "launch",
    "launched",
    "rollout",
    "rolled out",
    "go-live",
    "integrated",
    "integration",
    "partnership",
    "health system",
    "hospital",
    "ehr",
    "epic",
    "fhir",
}

OUTCOME_TERMS = {
    "outcome",
    "results",
    "reduced",
    "improved",
    "saved",
    "adoption",
    "abandoned",
    "scaled",
    "roi",
    "accuracy",
    "safety",
    "alert fatigue",
    "documentation burden",
}


def _state_path() -> Path:
    path = settings.data_dir / "product_state"
    path.mkdir(parents=True, exist_ok=True)
    return path / "production_watchlist.json"


def _read_watchlist() -> list[dict[str, Any]]:
    path = _state_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def _write_watchlist(items: list[dict[str, Any]]) -> None:
    _state_path().write_text(json.dumps(items, indent=2, default=str), encoding="utf-8")


def _signal_text(signal: dict[str, Any]) -> str:
    return " ".join(str(signal.get(key) or "") for key in ("title", "summary", "abstract", "description"))


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned[:96] or "deployment"


def _entity_hint(title: str) -> str:
    title = re.sub(r"\s+-\s+.*$", "", title).strip()
    title = re.split(r"\b(announces|launches|deploys|partners|raises|secures|receives)\b", title, flags=re.I)[0].strip()
    return title[:90] or "healthcare AI deployment"


def is_deployment_signal(signal: dict[str, Any]) -> bool:
    text = _signal_text(signal).lower()
    source = str(signal.get("source") or "").lower()
    source_match = source in {"implementation", "in_production", "fda", "funding", "earnings"}
    deployment_match = any(term in text for term in DEPLOYMENT_TERMS)
    clinical_match = any(term in text for term in ["clinical", "patient", "hospital", "health system", "ehr", "workflow"])
    return source_match and deployment_match and clinical_match


def update_production_watchlist(signals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remember deployment-like signals and assign a 12-18 month follow-up window."""
    now = datetime.now(timezone.utc)
    watchlist = _read_watchlist()
    existing_ids = {str(item.get("signal_id") or "") for item in watchlist}

    for signal in signals:
        if not is_deployment_signal(signal):
            continue

        signal_id = str(signal.get("signal_id") or signal.get("id") or _slug(str(signal.get("title") or "")))
        if signal_id in existing_ids:
            continue

        title = str(signal.get("title") or "Healthcare AI deployment")
        watchlist.append({
            "id": f"prod_{_slug(signal_id)}",
            "signal_id": signal_id,
            "title": title,
            "entity_hint": _entity_hint(title),
            "source": str(signal.get("source") or "unknown"),
            "url": signal.get("url"),
            "first_seen": now.isoformat(),
            "followup_due_start": (now + timedelta(days=365)).date().isoformat(),
            "followup_due_end": (now + timedelta(days=548)).date().isoformat(),
            "status": "watching",
        })
        existing_ids.add(signal_id)

    watchlist.sort(key=lambda item: str(item.get("first_seen") or ""), reverse=True)
    _write_watchlist(watchlist[:500])
    return watchlist[:500]


def due_production_followups(reference_date: datetime | None = None) -> list[dict[str, Any]]:
    today = (reference_date or datetime.now(timezone.utc)).date()
    due: list[dict[str, Any]] = []
    for item in _read_watchlist():
        try:
            due_start = datetime.fromisoformat(str(item.get("followup_due_start"))).date()
            due_end = datetime.fromisoformat(str(item.get("followup_due_end"))).date()
        except ValueError:
            continue
        if due_start <= today <= due_end and item.get("status") == "watching":
            due.append(item)
    return due


def production_followup_queries(max_items: int = 8) -> list[str]:
    queries = []
    for item in due_production_followups()[:max_items]:
        entity = str(item.get("entity_hint") or item.get("title") or "healthcare AI")
        queries.append(f'"{entity}" healthcare AI outcomes implementation results')
        queries.append(f'"{entity}" hospital AI deployment 12 months results')
    return queries


def production_watchlist() -> list[dict[str, Any]]:
    return _read_watchlist()
