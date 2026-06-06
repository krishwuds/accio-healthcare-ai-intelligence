"""Streamlit review dashboard — human-in-the-loop interface."""
import json
import hashlib
import streamlit as st
from datetime import datetime, timezone

from config.settings import settings
from config.database import SessionLocal, Prediction
from pipeline.confidence_scorer import ConfidenceScorer, FeedbackLoop
from pipeline.source_verifier import SourceVerifier
from publishing.beehiiv_client import BeehiivClient
from knowledge_graph.graph_manager import KnowledgeGraphManager


def require_login() -> bool:
    """Block dashboard if no password is configured or login fails."""
    if not settings.dashboard_password:
        st.error("Set DASHBOARD_PASSWORD in .env before launching the dashboard.")
        return False
    if st.session_state.get("authenticated"):
        return True
    password = st.text_input("Dashboard password", type="password")
    if st.button("Log in"):
        if password == settings.dashboard_password:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("Incorrect password")
    return False


def main():
    st.set_page_config(page_title="Accio Review Dashboard", page_icon="🔮", layout="wide")
    if not require_login():
        return
    st.title("🔮 Accio Review Dashboard")
    st.caption("Healthcare AI Intelligence Platform — Human-in-the-Loop Review")
    page = st.sidebar.selectbox("Navigate", ["📝 Review Drafts", "📊 Pipeline Stats", "🧠 Knowledge Graph", "🎯 Predictions", "⚙️ Settings"])
    if page == "📝 Review Drafts": review_drafts_page()
    elif page == "📊 Pipeline Stats": pipeline_stats_page()
    elif page == "🧠 Knowledge Graph": knowledge_graph_page()
    elif page == "🎯 Predictions": predictions_page()
    elif page == "⚙️ Settings": settings_page()


def review_drafts_page():
    st.header("Review Drafts")
    output_dir = settings.output_dir
    draft_files = sorted(output_dir.glob("draft_*.md"), reverse=True)
    if not draft_files:
        st.info("No drafts waiting for review. Run the pipeline to generate one.")
        return
    selected_file = st.selectbox("Select draft to review", draft_files, format_func=lambda f: f.stem)
    content = selected_file.read_text(encoding="utf-8")
    scorer = ConfidenceScorer(); verifier = SourceVerifier()
    scores = scorer.extract_scores(content)
    verification = verifier.verify_content(content)
    verification_summary = verifier.summarize(verification)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Claims", len(scores))
    col2.metric("⚠️ Flagged", sum(1 for s in scores if s["flagged"]))
    avg_conf = sum(s["confidence"] for s in scores) / len(scores) if scores else 0
    col3.metric("Avg Confidence", f"{avg_conf:.0%}")
    col4.metric("Source Issues", verification_summary["review"] + verification_summary["fail"])
    if verification_summary["review"] or verification_summary["fail"]:
        with st.expander("Source verification findings"):
            st.dataframe(verification, use_container_width=True)
    st.divider()
    edited_content = st.text_area("Edit the newsletter (Markdown)", value=content, height=500, key="editor")
    col_a, col_b, col_c, col_d = st.columns(4)
    with col_a:
        if st.button("✅ Approve & Save", type="primary"):
            approved_path = output_dir / f"approved_{selected_file.stem.replace('draft_', '')}.md"
            approved_path.write_text(edited_content, encoding="utf-8")
            st.success(f"Approved! Saved to {approved_path.name}")
    with col_b:
        if st.button("📤 Publish to Beehiiv"):
            if verification_summary["fail"]:
                st.error("Fix failed source verification items before publishing.")
            else:
                title = edited_content.split("\n")[0].strip("# ").strip()
                result = BeehiivClient().create_draft(title, edited_content)
                st.success(f"Published to Beehiiv! Post ID: {result.get('id', 'N/A')}") if result else st.error("Publishing failed. Check Beehiiv API key.")
    with col_c:
        if st.button("❌ Reject Draft"):
            selected_file.rename(output_dir / f"rejected_{selected_file.stem.replace('draft_', '')}.md")
            st.warning("Draft rejected and archived."); st.rerun()
    with col_d:
        if st.button("📋 Preview"):
            st.markdown(edited_content)
    st.divider(); st.subheader("Log a Correction")
    with st.form("feedback_form"):
        error_type = st.selectbox("Error type", ["factual", "relevance", "tone", "missing_context", "outdated"])
        agent_name = st.selectbox("Which agent made the error?", ["researcher", "clinical_critic", "market_analyst", "copywriter"])
        original = st.text_area("Original text"); corrected = st.text_area("Corrected text")
        if st.form_submit_button("Log Correction"):
            FeedbackLoop().log_correction(selected_file.stem, error_type, original, corrected, agent_name)
            st.success("Correction logged! Agents will learn from this.")


def pipeline_stats_page():
    st.header("Pipeline Statistics")
    stats = FeedbackLoop().get_error_stats()
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Corrections", stats["total"]); c2.metric("Error Types", len(stats.get("by_type", {}))); c3.metric("Agents with Errors", len(stats.get("by_agent", {})))
    if stats["by_type"]: st.bar_chart(stats["by_type"])
    if stats["by_agent"]: st.bar_chart(stats["by_agent"])
    st.subheader("Recent Outputs")
    for f in sorted(settings.output_dir.glob("*.md"), reverse=True)[:10]:
        st.text(f"{f.name} — {f.stat().st_size / 1024:.1f} KB")


def knowledge_graph_page():
    st.header("Knowledge Graph")
    try:
        kg = KnowledgeGraphManager(); stats = kg.get_stats()
        c1, c2 = st.columns(2); c1.metric("Total Entities", stats["total_entities"]); c2.metric("Total Relationships", stats["total_edges"])
        if stats["entity_types"]: st.bar_chart(stats["entity_types"])
        if stats["most_connected"]:
            for e in stats["most_connected"]: st.text(f"{e['name']} ({e['type']}) — {e['connections']} connections")
        if st.button("Export Graph JSON"):
            st.download_button("Download JSON", data=json.dumps(kg.export_json(), indent=2), file_name="knowledge_graph.json", mime="application/json")
    except Exception as e:
        st.warning(f"Knowledge graph not initialized yet: {e}")


def predictions_page():
    st.header("Prediction Scoreboard")
    db = SessionLocal()
    try:
        predictions = db.query(Prediction).order_by(Prediction.created_at.desc()).all()
        correct = sum(1 for p in predictions if p.outcome == "correct")
        resolved = sum(1 for p in predictions if p.outcome != "pending")
        accuracy = correct / resolved if resolved else 0
        c1, c2, c3 = st.columns(3); c1.metric("Total Predictions", len(predictions)); c2.metric("Resolved", resolved); c3.metric("Accuracy", f"{accuracy:.0%}")
        for pred in predictions:
            icon = {"pending": "⏳", "correct": "✅", "incorrect": "❌"}.get(pred.outcome, "❓")
            st.markdown(f"{icon} **{pred.prediction_text}** — `{pred.outcome}` — deadline: {pred.deadline.date()}")
        if predictions:
            st.subheader("Update Prediction Outcome")
            selected = st.selectbox("Prediction", predictions, format_func=lambda p: p.prediction_text[:100])
            outcome = st.selectbox("Outcome", ["pending", "correct", "incorrect"])
            evidence_url = st.text_input("Evidence URL", value=selected.evidence_url or "")
            if st.button("Save Outcome"):
                selected.outcome = outcome; selected.evidence_url = evidence_url or None; db.commit(); st.success("Prediction updated"); st.rerun()
        st.subheader("Add Manual Prediction")
        with st.form("manual_prediction"):
            text = st.text_area("Prediction text")
            category = st.selectbox("Category", ["fda", "funding", "hiring", "patent", "market", "clinical"])
            deadline = st.date_input("Deadline")
            confidence = st.slider("Confidence", 0.0, 1.0, 0.6, 0.05)
            if st.form_submit_button("Add Prediction") and text.strip():
                pred_id = hashlib.sha256(f"{text}|{deadline}".encode()).hexdigest()[:16]
                db.add(Prediction(id=pred_id, prediction_text=text.strip(), category=category, deadline=datetime.combine(deadline, datetime.min.time()).replace(tzinfo=timezone.utc), confidence=confidence, outcome="pending"))
                db.commit(); st.success("Prediction added"); st.rerun()
    finally:
        db.close()


def settings_page():
    st.header("Settings")
    st.json({"llm_model": settings.llm_model, "confidence_threshold": settings.confidence_threshold, "max_signals_per_newsletter": settings.max_signals_per_newsletter, "timezone": settings.timezone, "database_url": settings.database_url.split("///")[0] + "///***", "beehiiv_configured": bool(settings.beehiiv_api_key), "dashboard_password_configured": bool(settings.dashboard_password)})


if __name__ == "__main__":
    main()
