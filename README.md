# AI GitHub Portfolio Reviewer

An AI-powered tool that audits any public GitHub profile against a target job role — scoring repositories, analyzing technical depth, and generating a personalized improvement roadmap.

**🔗 Live App → [ai-github-portfolio-21838076260.us-central1.run.app](https://ai-github-portfolio-21838076260.us-central1.run.app)**

---

## What It Does

Enter a GitHub username and a target role (e.g. "Senior Backend Engineer"). The system fetches the user's public profile, top repositories, and README files, then runs a multi-step AI agent that produces:

- **Portfolio Score** (0–100) based on code quality, project relevance, and documentation
- **Technical Stack Analysis** — how the user's languages and tools align with the target role
- **Contribution & Activity Pattern** — repository update frequency, project variety
- **Missing Project Recommendations** — specific project ideas with suggested tech stacks
- **README Critique & Rewrite** — an elevator-pitch rewrite for the weakest repository README
- **Actionable Roadmap** — concrete next steps to reach the next score bracket

Returning users get a **progress comparison** against their previous review.

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Frontend                         │
│              (Vanilla HTML/CSS/JS)                  │
│         Dark GitHub-themed UI + Score Gauge         │
└──────────────────────┬──────────────────────────────┘
                       │  POST /analyze
                       ▼
┌─────────────────────────────────────────────────────┐
│                  FastAPI Backend                    │
│               backend/main.py                       │
│                                                     │
│  ┌───────────────────────────────────────────────┐  │
│  │           ReAct Agent (LangChain)             │  │
│  │         backend/agent/github_agent.py         │  │
│  │                                               │  │
│  │  Tools:                                       │  │
│  │  ├── fetch_github_portfolio_tool  (GitHub API)│  │
│  │  ├── read_github_memory_tool      (JSON file) │  │
│  │  └── save_github_review_tool      (JSON file) │  │
│  └───────────────────────────────────────────────┘  │
│                                                     │
│  LLM: Google Gemini 2.5 Flash                       │
└─────────────────────────────────────────────────────┘
```

### Key Components

| Component | Path | Purpose |
|---|---|---|
| API Server | `backend/main.py` | FastAPI app — serves frontend, exposes `/analyze` and `/health` endpoints |
| AI Agent | `backend/agent/github_agent.py` | LangChain ReAct agent with a detailed system prompt for portfolio auditing |
| GitHub Tool | `backend/agent/tools/github_tool.py` | Async functions to fetch user profiles, repos, and READMEs via the GitHub REST API |
| Memory Tool | `backend/agent/tools/memory.py` | JSON-based persistence — stores past review scores for returning-user comparisons |
| Frontend | `frontend/index.html` | Single-page UI with a status tracker, animated score gauge, and Markdown report renderer |

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Language** | Python 3.13 |
| **Web Framework** | FastAPI + Uvicorn |
| **AI / LLM** | Google Gemini 2.5 Flash via LangChain |
| **Agent Framework** | LangChain Classic (ReAct pattern) |
| **HTTP Client** | httpx (async) |
| **Frontend** | Vanilla HTML, CSS, JavaScript |
| **Package Manager** | uv |
| **Deployment** | Google Cloud Run (containerized) |
| **Container** | Docker (Python 3.13-slim base) |

---

## Project Structure

```
Session3/
├── backend/
│   ├── __init__.py
│   ├── main.py                    # FastAPI application entry point
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── github_agent.py        # ReAct agent definition + system prompt
│   │   └── tools/
│   │       ├── __init__.py
│   │       ├── github_tool.py     # GitHub REST API integration
│   │       └── memory.py          # JSON-based review history storage
│   └── memory_bank/
│       └── career_history.json    # Persisted review data
├── frontend/
│   └── index.html                 # Single-page frontend
├── Dockerfile                     # Container build definition
├── pyproject.toml                 # Project metadata & dependencies
├── uv.lock                       # Locked dependency versions
├── .env.example                   # Required environment variables template
└── README.md
```

---

## Getting Started

### Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/) package manager
- A [Google AI API Key](https://aistudio.google.com/apikey) (for Gemini)
- A [GitHub Personal Access Token](https://github.com/settings/tokens) (optional — increases rate limits from 60 to 5,000 requests/hour)

### Local Setup

1. **Clone the repository**

   ```bash
   git clone https://github.com/manav-darji-aiml/Github-Profile-Review.git
   cd Github-Profile-Review
   ```

2. **Create your environment file**

   ```bash
   cp .env.example .env
   ```

   Fill in the values:

   ```env
   GOOGLE_API_KEY=your_google_api_key_here
   GITHUB_TOKEN=your_github_pat_here
   PORT=8000
   ```

3. **Install dependencies**

   ```bash
   uv sync
   ```

4. **Run the server**

   ```bash
   uv run uvicorn backend.main:app --reload --port 8000
   ```

5. **Open in browser** → [http://localhost:8000](http://localhost:8000)

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Serves the frontend UI |
| `GET` | `/health` | Health check — returns model info and status |
| `POST` | `/analyze` | Runs the AI portfolio analysis |
| `GET` | `/history/{username}` | Retrieves past review data for a user |

### POST /analyze — Request Body

```json
{
  "github_username": "torvalds",
  "target_job": "Senior Open Source Engineer"
}
```

### POST /analyze — Response

```json
{
  "success": true,
  "report": "## 📊 Portfolio Score: 92/100\n...",
  "profile_name": "torvalds",
  "portfolio_score": 92,
  "target_job": "Senior Open Source Engineer",
  "reviewed_before": false,
  "error": null
}
```

---

## Deployment (Google Cloud Run)

The app is containerized and deployed to Google Cloud Run.

```bash
# Set your GCP project
gcloud config set project YOUR_PROJECT_ID

# Enable required APIs
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com

# Deploy from source
gcloud run deploy ai-github-portfolio \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_API_KEY=your_key,GITHUB_TOKEN=your_token
```

The Dockerfile uses `uv sync --frozen` for reproducible builds and dynamically binds to the `PORT` environment variable provided by Cloud Run.

---

## How the Agent Works

The system uses a **ReAct (Reasoning + Acting)** agent pattern:

1. **Memory Check** — Reads past review history for the user via `read_github_memory_tool`
2. **Data Fetch** — Pulls the user's GitHub profile, top 5 repositories (sorted by stars), and README contents for the top 3 repos via `fetch_github_portfolio_tool`
3. **Analysis** — The LLM (Gemini 2.5 Flash) reasons about code quality, project relevance, documentation maturity, and contribution patterns against the target role
4. **Report Generation** — Produces a structured Markdown report with scores, critiques, missing project ideas, and a roadmap
5. **Persistence** — Saves the review result via `save_github_review_tool` for future comparisons

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GOOGLE_API_KEY` | Yes | Google AI Studio API key for Gemini |
| `GITHUB_TOKEN` | No | GitHub PAT — raises API rate limit from 60 to 5,000 req/hr |
| `PORT` | No | Server port (defaults to `8000` locally, set by Cloud Run in production) |

---

## License

This project is for educational and personal use.

---

Built with Google Gemini + GitHub REST API + LangChain
