"""Database models for Accio platform."""
from sqlalchemy import create_engine, Column, String, Float, Integer, Text, DateTime, Boolean, JSON
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime, timezone

from config.settings import settings

Base = declarative_base()


class Signal(Base):
    """A single intelligence signal discovered by the pipeline."""
    __tablename__ = "signals"

    id = Column(String, primary_key=True)
    source = Column(String, nullable=False)          # arxiv, patents, fda, who, jobs, earnings
    title = Column(String, nullable=False)
    summary = Column(Text)
    raw_data = Column(JSON)
    url = Column(String)
    confidence_score = Column(Float, default=0.0)    # 0-1 from confidence scorer
    commercial_viability = Column(Float, default=0.0) # Market analyst score
    clinical_relevance = Column(Float, default=0.0)   # Clinical critic score
    tags = Column(JSON, default=list)                 # ["radiology", "fda", "series-b"]
    status = Column(String, default="pending")        # pending, approved, rejected, published
    reviewer_notes = Column(Text)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    published_at = Column(DateTime, nullable=True)


class Newsletter(Base):
    """A generated newsletter issue."""
    __tablename__ = "newsletters"

    id = Column(String, primary_key=True)
    issue_type = Column(String)                      # weekly_brief, midweek_signal, weekend_read
    title = Column(String)
    content_markdown = Column(Text)
    content_html = Column(Text)
    signal_ids = Column(JSON, default=list)
    status = Column(String, default="draft")         # draft, review, approved, published
    beehiiv_post_id = Column(String, nullable=True)
    scheduled_at = Column(DateTime, nullable=True)
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Prediction(Base):
    """A falsifiable prediction for the scoreboard."""
    __tablename__ = "predictions"

    id = Column(String, primary_key=True)
    prediction_text = Column(Text, nullable=False)
    category = Column(String)                        # fda, funding, hiring, patent
    deadline = Column(DateTime, nullable=False)
    outcome = Column(String, default="pending")      # pending, correct, incorrect
    evidence_url = Column(String, nullable=True)
    confidence = Column(Float, default=0.5)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class FeedbackLog(Base):
    """Tracks human corrections for the self-improving loop."""
    __tablename__ = "feedback_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    signal_id = Column(String)
    error_type = Column(String)                      # factual, relevance, tone, missing_context
    original_text = Column(Text)
    corrected_text = Column(Text)
    agent_name = Column(String)                      # which agent made the error
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class KnowledgeEntity(Base):
    """An entity in the knowledge graph."""
    __tablename__ = "knowledge_entities"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    entity_type = Column(String)                     # company, technology, patent, trial, person
    extra_data = Column(JSON, default=dict)
    first_seen = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_updated = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class KnowledgeEdge(Base):
    """A relationship between two entities."""
    __tablename__ = "knowledge_edges"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(String, nullable=False)
    target_id = Column(String, nullable=False)
    relationship = Column(String)                    # develops, acquired, partners_with, competes
    weight = Column(Float, default=1.0)
    extra_data = Column(JSON, default=dict)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class AlertRule(Base):
    """Real-time alert configuration."""
    __tablename__ = "alert_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    source = Column(String)                          # fda, patents, funding
    keywords = Column(JSON, default=list)
    min_confidence = Column(Float, default=0.8)
    is_active = Column(Boolean, default=True)
    last_triggered = Column(DateTime, nullable=True)


# Database setup
engine = create_engine(settings.database_url, echo=False)
SessionLocal = sessionmaker(bind=engine)


def init_db():
    """Create all tables."""
    Base.metadata.create_all(engine)


def get_db():
    """Get a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
