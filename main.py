"""
Accio — AI-Powered Healthcare Intelligence Platform

Usage:
    python main.py --run weekly_brief      # Run Monday newsletter pipeline
    python main.py --run midweek_signal    # Run Wednesday signal
    python main.py --run weekend_read      # Run Friday deep dive
    python main.py --run alert_check       # Run real-time alert check
    python main.py --run kg_update         # Update knowledge graph
    python main.py --publish <draft_path>  # Publish an approved draft
    python main.py --schedule              # Start the automated scheduler
    python main.py --dashboard             # Launch the review dashboard
    python main.py --api                   # Launch the FastAPI backend
    python main.py --stats                 # Show pipeline statistics
"""
import argparse
import subprocess
import sys
from loguru import logger

from config.database import init_db
from pipeline.orchestrator import Orchestrator
from scheduler.cron import PipelineScheduler
from pipeline.confidence_scorer import FeedbackLoop
from knowledge_graph.graph_manager import KnowledgeGraphManager


# Configure logging
logger.add("logs/accio_{time}.log", rotation="10 MB", retention="30 days")


def main():
    parser = argparse.ArgumentParser(
        description="Accio — AI-Powered Healthcare Intelligence Platform",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--run",
        choices=["weekly_brief", "midweek_signal", "weekend_read", "alert_check", "kg_update"],
        help="Run a specific pipeline task",
    )
    parser.add_argument(
        "--publish",
        type=str,
        help="Publish an approved draft (provide file path)",
    )
    parser.add_argument(
        "--schedule",
        action="store_true",
        help="Start the automated scheduler (runs 3x/week)",
    )
    parser.add_argument(
        "--dashboard",
        action="store_true",
        help="Launch the Streamlit review dashboard",
    )
    parser.add_argument(
        "--api",
        action="store_true",
        help="Launch the FastAPI backend for the React dashboard",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show pipeline and knowledge graph statistics",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Initialize the database and directories",
    )

    args = parser.parse_args()

    # Initialize database
    init_db()

    if args.init:
        logger.info("Database initialized successfully!")
        logger.info("Next steps:")
        logger.info("  1. Copy .env.example to .env and fill in your API keys")
        logger.info("  2. Run: python main.py --run weekly_brief")
        logger.info("  3. Review: python main.py --dashboard")
        return

    if args.run:
        orchestrator = Orchestrator()
        if args.run == "alert_check":
            result = orchestrator.run_alert_check()
            logger.info(f"Alert check complete: {len(result)} alerts")
        elif args.run == "kg_update":
            result = orchestrator.run_knowledge_graph_update()
            logger.info(f"Knowledge graph updated: {result}")
        else:
            result = orchestrator.run_newsletter(args.run)
            if result:
                logger.info(f"\nDraft ready for review: {result['draft_path']}")
                logger.info(f"Launch dashboard: python main.py --dashboard")
            else:
                logger.warning("Pipeline produced no output — check data sources")
        return

    if args.publish:
        orchestrator = Orchestrator()
        result = orchestrator.publish_approved(args.publish)
        logger.info(f"Publish result: {result}")
        return

    if args.schedule:
        orchestrator = Orchestrator()
        scheduler = PipelineScheduler(orchestrator)
        scheduler.run_forever()
        return

    if args.dashboard:
        logger.info("Launching review dashboard...")
        subprocess.run([
            sys.executable, "-m", "streamlit", "run",
            "review_dashboard/app.py",
            "--server.port", "8501",
        ])
        return

    if args.api:
        logger.info("Launching FastAPI backend...")
        subprocess.run([
            sys.executable, "-m", "uvicorn",
            "backend.api:app",
            "--reload",
            "--host", "127.0.0.1",
            "--port", "8000",
        ])
        return

    if args.stats:
        show_stats()
        return

    # No arguments — show help
    parser.print_help()
    print("\n🔮 Quick start:")
    print("  1. python main.py --init")
    print("  2. python main.py --run weekly_brief")
    print("  3. python main.py --dashboard")
    print("  4. python main.py --api")


def show_stats():
    """Display current platform statistics."""
    print("\n🔮 Accio Platform Statistics")
    print("=" * 40)

    # Feedback stats
    feedback = FeedbackLoop()
    stats = feedback.get_error_stats()
    print(f"\n📝 Feedback Loop:")
    print(f"   Total corrections: {stats['total']}")
    if stats['by_type']:
        print(f"   By type: {stats['by_type']}")
    if stats['by_agent']:
        print(f"   By agent: {stats['by_agent']}")

    # Knowledge graph stats
    try:
        kg = KnowledgeGraphManager()
        kg_stats = kg.get_stats()
        print(f"\n🧠 Knowledge Graph:")
        print(f"   Entities: {kg_stats['total_entities']}")
        print(f"   Relationships: {kg_stats['total_edges']}")
        if kg_stats['entity_types']:
            print(f"   Types: {kg_stats['entity_types']}")
        if kg_stats['most_connected']:
            print(f"   Top connected:")
            for e in kg_stats['most_connected'][:5]:
                print(f"     - {e['name']} ({e['type']}) — {e['connections']} connections")
    except Exception:
        print("\n🧠 Knowledge Graph: Not initialized yet")

    print()


if __name__ == "__main__":
    main()
