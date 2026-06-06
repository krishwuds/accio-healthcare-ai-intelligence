# Accio - Healthcare AI Intelligence Platform

Accio is an AI-powered research and publishing system that turns noisy healthcare AI news into a concise, reviewable newsletter workflow.

It was built to solve a real content operations problem: healthcare AI moves quickly across research papers, FDA activity, market signals, clinical evidence, and company announcements, but most teams do not have time to monitor every source, rank what matters, and turn it into a polished brief several times per week.

Accio automates that workflow while keeping a human editor in control.

## What Problem This Solves

Healthcare AI updates are scattered across many places:

- arXiv preprints and research papers
- FDA and WHO updates
- patents and product signals
- job market and implementation signals
- funding, company, and market activity
- social and community discussion

The challenge is not just collecting links. The harder problem is deciding what matters, checking the confidence of claims, writing the story in a useful format, and making it easy for a human to review before publishing.

Accio solves this by combining data collection, signal scoring, AI-assisted analysis, editorial review, and publishing support in one pipeline.

## What Accio Does

- Collects healthcare AI signals from multiple source categories.
- Scores and ranks signals by evidence, recency, market relevance, and implementation value.
- Uses specialized AI agents to analyze the research, clinical, market, and editorial angle.
- Generates newsletter drafts for weekly briefs, midweek updates, and weekend reads.
- Flags claims and source issues for human review.
- Tracks predictions and follow-up signals over time.
- Provides a FastAPI backend and React dashboard for a modern review experience.
- Includes a Streamlit review dashboard for the original editorial workflow.
- Supports publishing hooks for Beehiiv and social channels.

## System Architecture

```text
Data Sources          Intelligence Pipeline        Review + Publishing
-------------         ---------------------        -------------------
ArXiv                 Signal collection            React dashboard
FDA / WHO             Ranking + scoring            Streamlit dashboard
Patents               Source verification          Beehiiv publishing
Market signals        Multi-agent analysis         Social post drafts
Job boards            Newsletter generation        Prediction tracking
SEC / companies       Knowledge graph updates      Human approval
```

## Tech Stack

- Python 3.12
- FastAPI
- Streamlit
- SQLAlchemy + SQLite
- CrewAI / LangChain
- Anthropic Claude
- React 19
- Vite
- NetworkX
- Docker
- Beehiiv API integration

## Project Structure

```text
.
├── main.py                  # CLI entry point for pipeline, API, dashboard, scheduler
├── agents/                  # AI agent definitions and orchestration
├── alerts/                  # Real-time alert checks and email alerting
├── backend/                 # FastAPI backend for the React dashboard
├── config/                  # Settings and database models
├── data_sources/            # Source clients and signal aggregation
├── frontend/                # React + Vite dashboard
├── knowledge_graph/         # NetworkX knowledge graph management
├── pipeline/                # Newsletter pipeline, scoring, verification, predictions
├── publishing/              # Beehiiv and social distribution helpers
├── review_dashboard/        # Streamlit editorial review dashboard
├── scheduler/               # Scheduled pipeline runs
├── tests/                   # Focused pipeline and scoring tests
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

Generated runtime files such as `data/`, `output/`, `logs/`, local databases, `.env`, virtual environments, and frontend build output are intentionally excluded from git.

## Getting Started

### 1. Clone and set up Python

```bash
git clone git@github.com:krishwuds/accio-healthcare-ai-intelligence.git
cd accio

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` with your API keys. At minimum, the newsletter generation pipeline expects an LLM provider key such as:

```text
ANTHROPIC_API_KEY=your_key_here
```

Optional integrations include Beehiiv, Reddit, LinkedIn, Twitter/X, SMTP alerts, and Google API access.

### 3. Initialize the local database

```bash
python main.py --init
```

## Creating a Newsletter From Terminal

Run the weekly brief:

```bash
python main.py --run weekly_brief
```

Other supported newsletter jobs:

```bash
python main.py --run midweek_signal
python main.py --run weekend_read
```

Generated drafts are written to `output/` as Markdown files, with matching metadata JSON files for confidence scores, timings, and source verification details.

## Running the Dashboards

### React dashboard

Start the FastAPI backend:

```bash
python main.py --api
```

In a second terminal, start the frontend:

```bash
cd frontend
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:5173/
```

The React dashboard reads the API at:

```text
http://127.0.0.1:8000
```

### Streamlit review dashboard

```bash
python main.py --dashboard
```

Open:

```text
http://127.0.0.1:8501
```

## API Endpoints

The FastAPI backend exposes a review and intelligence API:

```text
GET    /api/health
GET    /api/overview
GET    /api/newsletters
GET    /api/newsletters/{newsletter_id}
POST   /api/newsletters/{newsletter_id}/publish
PUT    /api/newsletters/{newsletter_id}
GET    /api/signals
PATCH  /api/signals/{signal_id}/review
GET    /api/daily-brief
GET    /api/predictions
GET    /api/knowledge-graph
GET    /api/alerts
POST   /api/pipeline/run
GET    /api/pipeline/status
```

Interactive API docs are available after starting the backend:

```text
http://127.0.0.1:8000/docs
```

## Running Tests

```bash
source venv/bin/activate
python -m pytest tests
```

Frontend build check:

```bash
cd frontend
npm install
npm run build
```

## Docker

Run the scheduler and Streamlit dashboard with Docker Compose:

```bash
docker-compose up --build
```

## Main CLI Commands

| Command | Purpose |
| --- | --- |
| `python main.py --init` | Initialize database and local folders |
| `python main.py --run weekly_brief` | Generate a weekly newsletter brief |
| `python main.py --run midweek_signal` | Generate a shorter midweek signal brief |
| `python main.py --run weekend_read` | Generate a focused weekend deep dive |
| `python main.py --run alert_check` | Run real-time alert checks |
| `python main.py --run kg_update` | Update the knowledge graph |
| `python main.py --publish <draft_path>` | Publish an approved draft |
| `python main.py --dashboard` | Launch the Streamlit review dashboard |
| `python main.py --api` | Launch the FastAPI backend |
| `python main.py --schedule` | Start the scheduled pipeline |
| `python main.py --stats` | Show platform statistics |

## What I Learned Building This

This project explores how AI can be used as a practical editorial operations layer instead of just a one-shot writing tool. The most important design decision was keeping a human review step in the system, because healthcare content needs source visibility, claim confidence, and editorial control.

The result is a pipeline that can collect signals, rank them, draft a newsletter, surface risk areas, and give the editor a structured place to review before publishing.

## Security Notes

- Do not commit `.env`.
- Do not commit local database files such as `accio.db`.
- Do not commit generated newsletters, logs, or raw collected signal data unless you intentionally want to publish those artifacts.
- Review API keys and publishing credentials before enabling Beehiiv or social distribution.
