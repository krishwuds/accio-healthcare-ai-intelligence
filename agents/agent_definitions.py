"""Agent definitions for the Accio multi-agent crew.

Four specialized agents:
1. Researcher — cross-references sources, scores readiness
2. Clinical Critic — flags clinical relevance and workflow friction
3. Market Analyst — scores commercial viability
4. Copywriter — synthesizes into editorial-quality content
"""
from crewai import Agent, LLM
from config.settings import settings


def get_llm():
    """Get the configured CrewAI-native LLM for agents.

    CrewAI memory is intentionally disabled on agents to avoid implicit OpenAI
    dependencies. The model string should include provider prefix for CrewAI.
    Example: anthropic/claude-sonnet-4-20250514
    """
    model = settings.llm_model
    if not model.startswith("anthropic/"):
        model = f"anthropic/{model}"

    return LLM(
        model=model,
        api_key=settings.anthropic_api_key,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
    )


def _base_agent_kwargs() -> dict:
    return {
        "llm": get_llm(),
        "verbose": True,
        "allow_delegation": False,
        "memory": False,
    }


def create_researcher() -> Agent:
    return Agent(
        role="Healthcare AI Research Analyst",
        goal="Cross-reference ArXiv pre-prints, FDA clearances, patent filings, "
             "and WHO data to identify the most significant healthcare AI developments. "
             "Score each signal for technical readiness and novelty.",
        backstory=(
            "You are a senior research analyst with a PhD in biomedical informatics "
            "and 10 years of experience tracking healthcare technology. You specialize "
            "in identifying early signals — connecting a pre-print on ArXiv to a patent "
            "filing to an FDA submission before anyone else sees the pattern. You have "
            "deep knowledge of clinical AI regulatory pathways and can assess whether "
            "a technology is 6 months or 6 years from real-world deployment."
        ),
        **_base_agent_kwargs(),
    )


def create_clinical_critic() -> Agent:
    return Agent(
        role="Clinical Informatics Critic",
        goal="Evaluate each signal for clinical relevance, workflow integration "
             "challenges, and real-world implementation feasibility. Flag items where "
             "the AI hype exceeds the clinical reality.",
        backstory=(
            "You are a clinical informatics specialist who has spent 15 years in "
            "hospital IT departments, implementing EHR systems and clinical decision "
            "support tools. Your superpower is identifying workflow friction — the gap "
            "between lab performance and real clinical deployment. You are skeptical but fair."
        ),
        **_base_agent_kwargs(),
    )


def create_market_analyst() -> Agent:
    return Agent(
        role="Healthcare AI Market Analyst",
        goal="Assign a Commercial Viability Score (1-10) to each signal based on "
             "market size, competitive landscape, funding trends, and adoption signals "
             "from job postings and earnings calls.",
        backstory=(
            "You are a healthcare-focused venture analyst who has evaluated 500+ "
            "health-tech startups and advised institutional investors on AI deals. "
            "You combine quantitative signals with qualitative judgment about market timing."
        ),
        **_base_agent_kwargs(),
    )


def create_copywriter() -> Agent:
    return Agent(
        role="Healthcare Intelligence Editor",
        goal="Synthesize the analyzed signals into a compelling, high-authority "
             "newsletter that CTOs and investors will read, share, and act on.",
        backstory=(
            "You are a veteran healthcare technology journalist who can take a dense "
            "research paper and turn it into a 200-word insight that makes a CTO say "
            "'I need to know more about this.' You never hype without evidence."
        ),
        **_base_agent_kwargs(),
    )
