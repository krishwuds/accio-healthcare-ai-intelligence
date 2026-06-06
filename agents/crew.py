"""CrewAI crew orchestration — defines tasks and runs the agent pipeline."""
import json
from crewai import Crew, Task, Process
from loguru import logger

from agents.agent_definitions import (
    create_researcher,
    create_clinical_critic,
    create_market_analyst,
    create_copywriter,
)


class AccioCrew:
    """Orchestrates the 4-agent production crew."""

    def __init__(self):
        self.researcher = create_researcher()
        self.clinical_critic = create_clinical_critic()
        self.market_analyst = create_market_analyst()
        self.copywriter = create_copywriter()

    def run_weekly_brief(self, signals: list[dict], feedback_context: str = "") -> dict:
        """Run the full crew for a Monday Weekly Intelligence Brief."""
        return self._run_pipeline(
            signals=signals,
            issue_type="weekly_brief",
            max_signals=7,
            template_instructions=(
                "Create a comprehensive weekly intelligence brief with 5-7 key signals. "
                "Structure: 1) Lead Signal (most important), 2) Regulatory Watch, "
                "3) Research Radar (ArXiv/patents), 4) Market Moves (funding/hiring), "
                "5) The Bottom Line (what it means for readers). "
                "Each signal should have a bold headline, 2-3 sentence analysis, "
                "and a 'Why It Matters' callout."
            ),
            feedback_context=feedback_context,
        )

    def run_midweek_signal(self, signals: list[dict], feedback_context: str = "") -> dict:
        """Run a lighter crew for Wednesday Midweek Signal."""
        return self._run_pipeline(
            signals=signals,
            issue_type="midweek_signal",
            max_signals=3,
            template_instructions=(
                "Create a short, punchy midweek update with 2-3 breaking signals. "
                "Keep it under 400 words total. Each signal gets a bold headline "
                "and 2-3 sentences max. No preamble — lead with the news. "
                "End with one sentence: 'Full analysis in Monday's brief.'"
            ),
            feedback_context=feedback_context,
        )

    def run_weekend_read(self, signals: list[dict], feedback_context: str = "") -> dict:
        """Run the crew for Friday Weekend Read (deep dive)."""
        return self._run_pipeline(
            signals=signals,
            issue_type="weekend_read",
            max_signals=1,
            template_instructions=(
                "Create a deep-dive article (800-1000 words) on the single most "
                "significant signal. Structure: compelling hook, background context, "
                "technical explanation (accessible to a CTO), competitive landscape, "
                "and a forward-looking prediction. This should be shareable on LinkedIn."
            ),
            feedback_context=feedback_context,
        )

    def _run_pipeline(
        self,
        signals: list[dict],
        issue_type: str,
        max_signals: int,
        template_instructions: str,
        feedback_context: str = "",
    ) -> dict:
        """Run the full agent pipeline on collected signals."""

        signals_text = json.dumps(signals[:50], indent=2, default=str)
        feedback_note = ""
        if feedback_context:
            feedback_note = (
                f"\n\nIMPORTANT — Past feedback from the editor. Avoid these mistakes:\n"
                f"{feedback_context}"
            )

        # Task 1: Research & cross-reference
        research_task = Task(
            description=(
                f"Analyze these raw signals and identify the {max_signals} most significant ones. "
                f"Cross-reference across sources — a pre-print that matches a patent filing "
                f"or an FDA clearance is more significant than any single source. "
                f"For each signal, provide: title, source cross-references, "
                f"a confidence score (0.0-1.0) with justification, and a source URL."
                f"{feedback_note}\n\nRAW SIGNALS:\n{signals_text}"
            ),
            expected_output=(
                f"A ranked list of the top {max_signals} signals with: "
                "title, confidence score, source URLs, and cross-reference notes."
            ),
            agent=self.researcher,
        )

        # Task 2: Clinical critique
        clinical_task = Task(
            description=(
                "Review the researcher's top signals. For each one, assess:\n"
                "1. Clinical relevance (1-10): Does this matter to hospitals/clinicians?\n"
                "2. Workflow friction (High/Medium/Low): How hard is real-world implementation?\n"
                "3. Red flags: Any overblown claims or missing context?\n"
                "Be constructively skeptical. If a signal is hype, say so."
            ),
            expected_output=(
                "Each signal annotated with clinical relevance score, "
                "workflow friction assessment, and any red flags."
            ),
            agent=self.clinical_critic,
            context=[research_task],
        )

        # Task 3: Market analysis
        market_task = Task(
            description=(
                "Review the clinically-assessed signals. For each one, provide:\n"
                "1. Commercial Viability Score (1-10) with justification\n"
                "2. Market timing: Is this early, peak, or late stage?\n"
                "3. Key players: Who are the companies to watch?\n"
                "4. Investment signal: Buy, Watch, or Ignore?\n"
                "Back every score with evidence from the data."
            ),
            expected_output=(
                "Each signal with commercial viability score, market timing, "
                "key players, and investment signal."
            ),
            agent=self.market_analyst,
            context=[research_task, clinical_task],
        )

        # Task 4: Write the newsletter
        write_task = Task(
            description=(
                f"Write the final newsletter using ALL analysis from the team.\n\n"
                f"INSTRUCTIONS: {template_instructions}\n\n"
                f"For each signal include the confidence score and source URL "
                f"in a [Source: URL | Confidence: X%] tag at the end.\n\n"
                f"Write in a tone that is authoritative but accessible. "
                f"No fluff. Every sentence must earn its place."
            ),
            expected_output=(
                "A complete newsletter in Markdown format, ready for human review. "
                "Each claim tagged with confidence score and source."
            ),
            agent=self.copywriter,
            context=[research_task, clinical_task, market_task],
        )

        # Assemble and run crew
        crew = Crew(
            agents=[self.researcher, self.clinical_critic, self.market_analyst, self.copywriter],
            tasks=[research_task, clinical_task, market_task, write_task],
            process=Process.sequential,
            verbose=True,
        )

        logger.info(f"Running {issue_type} pipeline with {len(signals)} input signals")
        result = crew.kickoff()

        return {
            "issue_type": issue_type,
            "content": str(result),
            "signals_processed": len(signals),
            "max_signals": max_signals,
        }
