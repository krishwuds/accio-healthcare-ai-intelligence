"""Knowledge graph manager.

Builds and maintains a living map of the healthcare AI ecosystem:
companies ↔ technologies ↔ patents ↔ FDA clearances ↔ clinical trials.

New nodes and edges are added weekly from the pipeline.
"""
import hashlib
import json
import networkx as nx
from datetime import datetime, timezone
from loguru import logger

from config.database import SessionLocal, KnowledgeEntity, KnowledgeEdge


class KnowledgeGraphManager:
    """Manages the healthcare AI knowledge graph."""

    # Entity extraction patterns by source
    ENTITY_EXTRACTORS = {
        "arxiv": ["authors", "categories"],
        "patents": ["assignee", "patent_id"],
        "fda": ["applicant", "k_number", "pma_number"],
        "jobs": ["company"],
        "earnings": ["ticker"],
    }

    # Relationship types
    RELATIONSHIPS = [
        "develops",        # company → technology
        "filed_patent",    # company → patent
        "received_clearance",  # company → fda_clearance
        "competes_with",   # company → company
        "researches",      # company → research_area
        "hires_for",       # company → technology_area
    ]

    def __init__(self):
        self.graph = nx.DiGraph()
        self._load_from_db()

    def _load_from_db(self):
        """Load existing graph from database."""
        db = SessionLocal()
        try:
            entities = db.query(KnowledgeEntity).all()
            edges = db.query(KnowledgeEdge).all()

            for entity in entities:
                self.graph.add_node(
                    entity.id,
                    name=entity.name,
                    entity_type=entity.entity_type,
                    metadata=entity.metadata or {},
                )

            for edge in edges:
                self.graph.add_edge(
                    edge.source_id,
                    edge.target_id,
                    relationship=edge.relationship,
                    weight=edge.weight,
                    metadata=edge.metadata or {},
                )

            logger.info(f"Knowledge graph loaded: {len(entities)} entities, {len(edges)} edges")
        finally:
            db.close()

    def ingest_signals(self, signals: list[dict]):
        """Extract entities and relationships from new signals."""
        new_entities = 0
        new_edges = 0
        db = SessionLocal()

        try:
            for signal in signals:
                source = signal.get("source", "")
                entities_found = self._extract_entities(signal)

                for entity in entities_found:
                    if not self.graph.has_node(entity["id"]):
                        self.graph.add_node(entity["id"], **entity)
                        db_entity = KnowledgeEntity(
                            id=entity["id"],
                            name=entity["name"],
                            entity_type=entity["entity_type"],
                            metadata=entity.get("metadata", {}),
                        )
                        db.merge(db_entity)
                        new_entities += 1

                # Create edges between entities found in the same signal
                for i, e1 in enumerate(entities_found):
                    for e2 in entities_found[i + 1:]:
                        rel = self._infer_relationship(e1, e2, source)
                        if rel and not self.graph.has_edge(e1["id"], e2["id"]):
                            self.graph.add_edge(
                                e1["id"], e2["id"],
                                relationship=rel,
                                weight=1.0,
                            )
                            db_edge = KnowledgeEdge(
                                source_id=e1["id"],
                                target_id=e2["id"],
                                relationship=rel,
                                weight=1.0,
                            )
                            db.add(db_edge)
                            new_edges += 1

            db.commit()
            logger.info(f"Knowledge graph updated: +{new_entities} entities, +{new_edges} edges")

        except Exception as e:
            db.rollback()
            logger.error(f"Knowledge graph ingestion failed: {e}")
        finally:
            db.close()

    def _extract_entities(self, signal: dict) -> list[dict]:
        """Extract named entities from a signal."""
        entities = []
        source = signal.get("source", "")

        # Extract company/org entities
        for field in ["applicant", "assignee", "company", "ticker"]:
            value = signal.get(field, "") or signal.get("raw_data", {}).get(field, "")
            if value and value.strip():
                entity_id = f"org_{hashlib.md5(value.strip().lower().encode()).hexdigest()[:12]}"
                entities.append({
                    "id": entity_id,
                    "name": value.strip(),
                    "entity_type": "company",
                    "metadata": {"source": source},
                })

        # Extract technology entities from title
        title = signal.get("title", "")
        tech_keywords = [
            "radiology", "pathology", "NLP", "computer vision", "robotics",
            "drug discovery", "genomics", "wearable", "telehealth", "EHR",
        ]
        for kw in tech_keywords:
            if kw.lower() in title.lower():
                entity_id = f"tech_{hashlib.md5(kw.lower().encode()).hexdigest()[:12]}"
                entities.append({
                    "id": entity_id,
                    "name": kw,
                    "entity_type": "technology",
                    "metadata": {"source": source},
                })

        # Patent and FDA clearance as entities
        if source == "patents":
            pid = signal.get("patent_id", "")
            if pid:
                entities.append({
                    "id": f"patent_{hashlib.md5(pid.encode()).hexdigest()[:12]}",
                    "name": f"Patent: {pid}",
                    "entity_type": "patent",
                    "metadata": {"patent_id": pid, "title": title[:100]},
                })

        if source == "fda":
            k_num = signal.get("k_number", "") or signal.get("pma_number", "")
            if k_num:
                entities.append({
                    "id": f"fda_{hashlib.md5(k_num.encode()).hexdigest()[:12]}",
                    "name": f"FDA: {k_num}",
                    "entity_type": "fda_clearance",
                    "metadata": {"clearance_id": k_num, "type": signal.get("clearance_type", "")},
                })

        return entities

    def _infer_relationship(self, e1: dict, e2: dict, source: str) -> str | None:
        """Infer the relationship type between two entities."""
        t1, t2 = e1["entity_type"], e2["entity_type"]

        mapping = {
            ("company", "technology"): "develops",
            ("company", "patent"): "filed_patent",
            ("company", "fda_clearance"): "received_clearance",
            ("company", "company"): "co_mentioned_with",
            ("technology", "patent"): "referenced_in",
            ("technology", "fda_clearance"): "cleared_for",
        }

        return mapping.get((t1, t2)) or mapping.get((t2, t1))

    def get_stats(self) -> dict:
        """Get graph statistics."""
        return {
            "total_entities": self.graph.number_of_nodes(),
            "total_edges": self.graph.number_of_edges(),
            "entity_types": self._count_by_type(),
            "most_connected": self._top_connected(10),
        }

    def _count_by_type(self) -> dict:
        """Count entities by type."""
        counts = {}
        for _, data in self.graph.nodes(data=True):
            etype = data.get("entity_type", "unknown")
            counts[etype] = counts.get(etype, 0) + 1
        return counts

    def _top_connected(self, n: int) -> list[dict]:
        """Get the most connected entities."""
        degree_map = dict(self.graph.degree())
        sorted_nodes = sorted(degree_map.items(), key=lambda x: x[1], reverse=True)[:n]
        result = []
        for node_id, degree in sorted_nodes:
            data = self.graph.nodes.get(node_id, {})
            result.append({
                "id": node_id,
                "name": data.get("name", "Unknown"),
                "type": data.get("entity_type", "unknown"),
                "connections": degree,
            })
        return result

    def export_json(self) -> dict:
        """Export graph as JSON for D3.js visualization."""
        nodes = []
        for node_id, data in self.graph.nodes(data=True):
            nodes.append({
                "id": node_id,
                "name": data.get("name", ""),
                "type": data.get("entity_type", ""),
                "connections": self.graph.degree(node_id),
            })

        edges = []
        for src, tgt, data in self.graph.edges(data=True):
            edges.append({
                "source": src,
                "target": tgt,
                "relationship": data.get("relationship", ""),
                "weight": data.get("weight", 1.0),
            })

        return {"nodes": nodes, "edges": edges}
