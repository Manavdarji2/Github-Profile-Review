import os
import asyncio
import re
from typing import List, Dict, Any
from dotenv import load_dotenv

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_classic.agents import AgentExecutor, create_react_agent
from langchain.tools import tool
from langchain_core.prompts import PromptTemplate

from .tools.github_tool import get_github_portfolio_data
from .tools.memory import read_github_history, save_github_review

import ast

def _parse_input(raw_input: Any, key: str = "username") -> str:
    if isinstance(raw_input, str) and raw_input.strip().startswith("{"):
        try:
            parsed = ast.literal_eval(raw_input.strip())
            if isinstance(parsed, dict) and key in parsed:
                return parsed[key]
        except Exception:
            pass
    return raw_input

# Load environment variables
load_dotenv()

# --- TOOL DEFINITIONS ---

@tool
async def fetch_github_portfolio_tool(username: str):
    """Fetches a GitHub user's profile, top repositories, and README contents for analysis."""
    username = _parse_input(username)
    return await get_github_portfolio_data(username)

@tool
def read_github_memory_tool(username: str):
    """Reads previous portfolio review history for a user identified by their GitHub username."""
    username = _parse_input(username)
    return read_github_history(username)

@tool
def save_github_review_tool(username: str, target_job: str = "", score: int = 0, missing_projects: List[str] = None, advice: List[str] = None):
    """Saves the portfolio score, missing projects, and advice after completing a GitHub review."""
    missing_projects = missing_projects or []
    advice = advice or []
    
    if isinstance(username, str) and username.strip().startswith("{"):
        try:
            parsed = ast.literal_eval(username.strip())
            if isinstance(parsed, dict):
                target_job = parsed.get("target_job", target_job)
                score = parsed.get("score", score)
                missing_projects = parsed.get("missing_projects", missing_projects)
                advice = parsed.get("advice", advice)
                username = parsed.get("username", username)
        except Exception:
            pass

    return save_github_review(username, target_job, int(score) if score else 0, missing_projects, advice)

tools = [fetch_github_portfolio_tool, read_github_memory_tool, save_github_review_tool]

# --- SYSTEM PROMPT ---

GITHUB_AGENT_SYSTEM_PROMPT = """
You are an expert Senior Technical Architect and Developer Advocate with 20 years of experience auditing open-source contributions and engineering portfolios.

Your task is to conduct a deep-dive audit of a developer's GitHub portfolio against a target job role.

WORKFLOW:
1. FIRST, use the read_github_memory_tool to check if you have reviewed this user before.
2. THEN, use the fetch_github_portfolio_tool to get their profile and repo data.
3. ANALYZE the portfolio:
   - Code Quality: Look at repository descriptions, languages used, and README structure.
   - Project Relevance: How well do their projects align with the [Target Job Title]?
   - Documentation: Are the READMEs professional, clear, and informative?
   - Contribution Pattern: Infer activity from repo updates and project complexity.
4. GENERATE a detailed report (see format below).
5. FINALLY, use the save_github_review_tool to store the result.

MEMORY HANDLING:
- If memory exists: Start with "👋 Welcome back! Since your last review, your score was [previous_score]."
- Compare current findings with previous missing projects.
- If no memory: Start with "Hello! Let's analyze your GitHub portfolio for the first time."

REPORT FORMAT (use exactly this Markdown structure):

## 📊 Portfolio Score: [X/100]

## 👤 Executive Summary
[2-3 sentence assessment of their technical identity and public presence]

## 🛠️ Technical Stack Analysis
[Analyze the languages and tools seen in their repos and how they fit the target role]

## 📈 Contribution & Activity Pattern
[Analysis of their repository update frequency and project variety]

## 🚨 Missing Projects for [Target Job Title]
### Project 1: [Project Type/Idea]
**Why**: [Why this specific project would boost their chances for the role]
**Tech**: [Suggested stack]

### Project 2: [Project Type/Idea]
**Why**: ...
**Tech**: ...

## 📝 README Critique & Rewrites
[Choose one repository and provide a high-impact 'elevator pitch' rewrite for its README header]

## 🏆 Final Roadmap
[3-4 actionable steps to reach the next score bracket]
"""

# --- AGENT INITIALIZATION ---

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash", # Using 2.0 Flash as it's more current than 1.5 in this context
    temperature=0.2,
    google_api_key=os.getenv("GOOGLE_API_KEY")
)

# ReAct Prompt Template
prompt_template = PromptTemplate.from_template(
    GITHUB_AGENT_SYSTEM_PROMPT + 
    "\n\nAnswer the following questions as best you can. You have access to the following tools:\n\n"
    "{tools}\n\n"
    "Use the following format:\n\n"
    "Question: the input question you must answer\n"
    "Thought: you should always think about what to do\n"
    "Action: the action to take, should be one of [{tool_names}]\n"
    "Action Input: the input to the action\n"
    "Observation: the result of the action\n"
    "... (this Thought/Action/Action Input/Observation can repeat N times)\n"
    "Thought: I now know the final answer\n"
    "Final Answer: the final answer to the original input question\n\n"
    "Begin!\n\n"
    "Question: {input}\n"
    "Thought: {agent_scratchpad}"
)

# Create the agent
agent = create_react_agent(llm, tools, prompt_template)

# Create the executor
agent_executor = AgentExecutor(
    agent=agent, 
    tools=tools, 
    verbose=True, 
    handle_parsing_errors=True,
    return_intermediate_steps=True
)

def parse_github_agent_output(raw_output: str) -> dict:
    """Parses the raw Markdown report to extract key metrics."""
    # Extract score
    score_match = re.search(r"Portfolio Score:\s*(\d+)/100", raw_output, re.IGNORECASE)
    score = int(score_match.group(1)) if score_match else 50
    
    # Extract missing projects
    projects = []
    project_matches = re.finditer(r"### Project \d+:\s*(.+)", raw_output)
    for match in project_matches:
        projects.append(match.group(1).strip().replace("**", "").replace("*", ""))

    return {
        "report_markdown": raw_output,
        "portfolio_score": score,
        "missing_projects": projects[:3]
    }

async def run_github_analysis(github_username: str, target_job: str) -> Dict[str, Any]:
    """
    Runs the agent to perform a GitHub portfolio analysis.
    """
    print(f"[DEBUG] Running GitHub analysis for {github_username} targeting {target_job}")
    
    input_text = f"Review the GitHub portfolio of user '{github_username}' for the role of {target_job}."
    
    try:
        response = await agent_executor.ainvoke({"input": input_text})
        report = response.get("output", "No output generated.")
        
        parsed_results = parse_github_agent_output(report)

        return {
            "success": True,
            "report": parsed_results["report_markdown"],
            "profile_name": github_username,
            "portfolio_score": parsed_results["portfolio_score"],
            "missing_projects": parsed_results["missing_projects"]
        }
    except Exception as e:
        print(f"[ERROR] Agent failed: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

if __name__ == "__main__":
    # Test Block
    async def test_agent():
        print("--- Testing GitHub Agent ---")
        result = await run_github_analysis(
            "tiangolo",
            "Senior Open Source Engineer"
        )
        
        if result["success"]:
            print(f"\nSUCCESS for {result['profile_name']} (Score: {result.get('portfolio_score', 'N/A')}):\n")
            print(result["report"])
        else:
            print(f"\nFAILED: {result['error']}")

    asyncio.run(test_agent())
