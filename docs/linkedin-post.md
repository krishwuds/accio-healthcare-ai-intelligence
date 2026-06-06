# LinkedIn Post Draft

I built Accio, an AI-powered healthcare intelligence platform that turns noisy healthcare AI updates into a reviewable newsletter workflow.

The problem I wanted to solve:

Healthcare AI moves fast across research papers, FDA updates, patents, company announcements, clinical evidence, funding news, and implementation signals. It is hard to monitor all of that manually, and even harder to decide what actually matters.

What Accio does:

- Collects healthcare AI signals from multiple sources
- Scores and ranks them by relevance, evidence, recency, and implementation value
- Uses specialized AI agents to analyze research, clinical, market, and editorial angles
- Generates newsletter drafts for weekly briefs and shorter updates
- Flags source and confidence issues for human review
- Provides both a FastAPI backend and React dashboard for reviewing intelligence

The key design choice was keeping a human editor in the loop. I did not want a system that blindly publishes AI-written content. I wanted a workflow that helps an editor move faster while still reviewing claims, sources, and confidence.

Tech stack:
Python, FastAPI, Streamlit, React, Vite, SQLAlchemy, SQLite, NetworkX, CrewAI, LangChain, Claude, Docker, and Beehiiv API integrations.

This project helped me think more deeply about AI as an operations layer, not just a writing tool. The useful part is not only generating text; it is collecting signals, ranking them, tracking confidence, and giving humans a better review surface.

GitHub: https://github.com/krishwuds/accio-healthcare-ai-intelligence
