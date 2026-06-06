"""Signal ranking, quality scoring, and duplicate removal."""
from __future__ import annotations
import hashlib, re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any
from loguru import logger
from config.settings import settings

SOURCE_WEIGHTS={
    "fda":1.0,
    "evidence":0.95,
    "clinical_trials":0.92,
    "in_production":0.92,
    "reimbursement":0.9,
    "funding":0.9,
    "implementation":0.88,
    "sec":0.9,
    "earnings":0.85,
    "patents":0.75,
    "arxiv":0.7,
    "who":0.65,
    "jobs":0.55,
}
HIGH_VALUE_KEYWORDS={
    "fda","clearance","510(k)","clinical","trial","radiology","workflow","ehr","epic",
    "reimbursement","cms","cpt","hcpcs","payer","coverage","implementation","fhir",
    "model monitoring","drift","outcome","deployment","real-world","validation",
    "pubmed","prospective","randomized","bias","safety","evidence","patent","funding",
    "raises","series","investment","startup","acquisition","partnership","hospital",
    "diagnostic",
}

def _text(s:dict[str,Any])->str:
    return " ".join(str(s.get(k,"")) for k in ("title","summary","abstract","description"))

def _parse_date(v):
    if isinstance(v,datetime): return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    if isinstance(v,str):
        try: return datetime.fromisoformat(v.replace('Z','+00:00')).astimezone(timezone.utc)
        except ValueError: return None
    return None

def _recency_score(s):
    dt=None
    for k in ("published","published_at","date","created_at","updated_at"):
        dt=_parse_date(s.get(k))
        if dt: break
    if not dt: return 0.35
    age=max((datetime.now(timezone.utc)-dt).days,0)
    return 1.0 if age<=7 else 0.8 if age<=30 else 0.55 if age<=90 else 0.25

def _keyword_score(s):
    body=_text(s).lower(); hits=sum(1 for kw in HIGH_VALUE_KEYWORDS if kw in body)
    return min(hits/6,1.0) if body.strip() else 0.0

def score_signal(s):
    source=SOURCE_WEIGHTS.get(str(s.get('source','')).lower(),0.45)
    url=1.0 if s.get('url') else 0.35
    return round(max(0,min(1,0.30*source+0.25*_recency_score(s)+0.25*_keyword_score(s)+0.20*url)),3)

def canonical_key(s):
    title=re.sub(r"\W+"," ",str(s.get('title','')).lower()).strip()
    url=str(s.get('url','')).strip().lower()
    base=url or title or _text(s)[:120].lower()
    return hashlib.sha256(base.encode('utf-8')).hexdigest()[:16]

def dedupe_signals(signals,threshold=0.88):
    kept=[]; seen=set()
    for s in signals:
        key=canonical_key(s); title=str(s.get('title','')).lower()
        if key in seen: continue
        if any(title and SequenceMatcher(None,title,str(e.get('title','')).lower()).ratio()>=threshold for e in kept): continue
        seen.add(key); kept.append(s)
    logger.info('Deduped signals: {} -> {}',len(signals),len(kept))
    return kept

def rank_signals(signals, limit=None):
    """Rank signals while preserving source diversity.

    Without balancing, high-volume sources like ArXiv or funding news can crowd out
    lower-volume but high-value sources like FDA and WHO. This keeps the best items
    overall, but reserves space for clinical/regulatory/global-health sources when
    they are available.
    """
    max_items = limit or settings.max_ranked_signals_for_agents

    scored = []
    for s in dedupe_signals(signals):
        e = dict(s)
        e["source"] = str(e.get("source", "unknown")).lower()
        e["signal_id"] = e.get("id") or canonical_key(e)
        e["quality_score"] = score_signal(e)
        if e["quality_score"] >= settings.min_signal_quality_score:
            scored.append(e)

    scored.sort(key=lambda x: x["quality_score"], reverse=True)

    by_source = {}
    for item in scored:
        by_source.setdefault(item.get("source", "unknown"), []).append(item)

    source_counts = {source: len(items) for source, items in by_source.items()}
    logger.info("Ranked source availability: {}", source_counts)

    # Target source mix for a 30-signal newsletter review queue.
    # If a source has fewer items than its quota, the remaining slots are filled by overall rank.
    base_quotas = {
        "fda": 6,
        "evidence": 4,
        "clinical_trials": 3,
        "implementation": 3,
        "reimbursement": 3,
        "in_production": 3,
        "who": 4,
        "funding": 8,
        "arxiv": 12,
        "patents": 3,
        "earnings": 3,
        "jobs": 2,
    }

    selected = []
    selected_ids = set()

    def add_item(item):
        sid = item.get("signal_id") or canonical_key(item)
        if sid in selected_ids:
            return False
        selected_ids.add(sid)
        selected.append(item)
        return True

    # First pass: reserve slots for important sources.
    for source, quota in base_quotas.items():
        if len(selected) >= max_items:
            break
        for item in by_source.get(source, [])[:quota]:
            if len(selected) >= max_items:
                break
            add_item(item)

    # Second pass: fill remaining slots by pure quality score.
    for item in scored:
        if len(selected) >= max_items:
            break
        add_item(item)

    selected.sort(key=lambda x: x["quality_score"], reverse=True)
    final_counts = {}
    for item in selected:
        source = item.get("source", "unknown")
        final_counts[source] = final_counts.get(source, 0) + 1

    logger.info("Ranked {} signals; {} passed threshold; selected source mix: {}", len(signals), len(scored), final_counts)
    return selected[:max_items]
