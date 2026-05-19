import os
import time
import urllib.parse
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from dotenv import load_dotenv
from contextlib import asynccontextmanager

from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Import agent and tools
from .agent.github_agent import run_github_analysis
from .agent.tools.memory import read_github_history

# Load environment variables
load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    google_key = os.getenv("GOOGLE_API_KEY")
    github_token = os.getenv("GITHUB_TOKEN")
    port = os.getenv("PORT", "8000")
    
    missing = []
    if not google_key: missing.append("GOOGLE_API_KEY")
    # GITHUB_TOKEN is optional but recommended for higher rate limits
    
    if not google_key:
        print(f"ERROR: Missing required environment variables: {', '.join(missing)}")
    else:
        print(f"AI GitHub Portfolio Reviewer starting on port {port}")
        if not github_token:
            print("WARNING: GITHUB_TOKEN not found. API rate limits will be restricted (60 req/hr).")
    yield

app = FastAPI(title="AI GitHub Portfolio Reviewer API", lifespan=lifespan)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For development; restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- MODELS ---

class AnalyzeRequest(BaseModel):
    github_username: str = Field(..., min_length=1, max_length=39)
    target_job: str = Field(..., min_length=3, max_length=100)

    @field_validator("github_username")
    @classmethod
    def validate_github_username(cls, v: str) -> str:
        v = v.strip()
        # GitHub usernames can only contain alphanumeric characters or hyphens.
        # They cannot start or end with a hyphen, and cannot have multiple consecutive hyphens.
        if not v:
            raise ValueError("Username cannot be empty")
        if v.startswith("-") or v.endswith("-") or "--" in v:
            raise ValueError("Invalid GitHub username format")
        return v

# --- MIDDLEWARE ---

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration = round((time.time() - start_time) * 1000, 2)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {request.method} {request.url.path} - {response.status_code} - {duration}ms")
    return response

# --- ENDPOINTS ---

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "model": "gemini-2.5-flash",
    }

@app.post("/analyze")
async def analyze_portfolio(request: AnalyzeRequest):
    try:
        # Check if user has been reviewed before
        existing_history = read_github_history(request.github_username)
        reviewed_before = existing_history is not None

        # Run the agent analysis
        result = await run_github_analysis(request.github_username, request.target_job)
        
        if not result["success"]:
            return {
                "success": False,
                "error": result.get("error", "An unknown error occurred during analysis")
            }

        return {
            "success": True,
            "report": result["report"],
            "profile_name": result["profile_name"],
            "portfolio_score": result.get("portfolio_score", 50),
            "target_job": request.target_job,
            "reviewed_before": reviewed_before,
            "error": None
        }
    except Exception as e:
        print(f"[ERROR] Endpoint failure: {str(e)}")
        return {
            "success": False, 
            "error": f"Internal Server Error: {str(e)}"
        }

@app.get("/history/{github_username}")
async def get_history(github_username: str):
    history = read_github_history(github_username)
    if not history:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No history found for this GitHub user"
        )
    
    return history

@app.get("/")
async def serve_frontend():
    return FileResponse(os.path.join("frontend", "index.html"))

app.mount("/", StaticFiles(directory="frontend", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
