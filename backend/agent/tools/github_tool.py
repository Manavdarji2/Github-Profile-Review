import os
import asyncio
import httpx
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
BASE_URL = "https://api.github.com"

async def fetch_github_user(username: str) -> Dict[str, Any]:
    """
    Fetches basic GitHub profile information for a given username.
    """
    url = f"{BASE_URL}/users/{username}"
    headers = {
        "Accept": "application/vnd.github.v3+json",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers)
            if response.status_code == 200:
                user_data = response.json()
                return {
                    "login": user_data.get("login"),
                    "name": user_data.get("name"),
                    "bio": user_data.get("bio"),
                    "public_repos": user_data.get("public_repos"),
                    "followers": user_data.get("followers"),
                    "created_at": user_data.get("created_at"),
                    "blog": user_data.get("blog"),
                    "location": user_data.get("location")
                }
            elif response.status_code == 404:
                return {"error": f"User '{username}' not found."}
            else:
                return {"error": f"GitHub API error: {response.status_code} - {response.text}"}
        except Exception as e:
            return {"error": f"Internal error fetching user: {str(e)}"}

async def fetch_user_repos(username: str, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Fetches the public repositories for a user, sorted by stars.
    """
    url = f"{BASE_URL}/users/{username}/repos"
    params = {
        "sort": "updated",
        "per_page": 30 # Fetch more to sort by stars later or just use recent
    }
    headers = {
        "Accept": "application/vnd.github.v3+json",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, params=params)
            if response.status_code == 200:
                repos = response.json()
                # Sort by stars descending
                sorted_repos = sorted(repos, key=lambda x: x.get("stargazers_count", 0), reverse=True)
                
                result = []
                for repo in sorted_repos[:limit]:
                    result.append({
                        "name": repo.get("name"),
                        "description": repo.get("description"),
                        "language": repo.get("language"),
                        "stars": repo.get("stargazers_count"),
                        "forks": repo.get("forks_count"),
                        "updated_at": repo.get("updated_at"),
                        "html_url": repo.get("html_url")
                    })
                return result
            else:
                return []
        except Exception as e:
            print(f"Error fetching repos: {e}")
            return []

async def fetch_repo_readme(username: str, repo_name: str) -> Optional[str]:
    """
    Fetches the content of the README.md file for a repository.
    """
    url = f"{BASE_URL}/repos/{username}/{repo_name}/readme"
    headers = {
        "Accept": "application/vnd.github.v3.raw",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"token {GITHUB_TOKEN}"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers)
            if response.status_code == 200:
                return response.text
            else:
                return None
        except Exception as e:
            print(f"Error fetching readme for {repo_name}: {e}")
            return None

async def get_github_portfolio_data(username: str) -> Dict[str, Any]:
    """
    Aggregates user profile, top repos, and their readmes into a single object.
    """
    user_info = await fetch_github_user(username)
    if "error" in user_info:
        return user_info

    repos = await fetch_user_repos(username, limit=5)
    
    # Fetch READMEs for top 3 repos
    for i in range(min(len(repos), 3)):
        readme = await fetch_repo_readme(username, repos[i]["name"])
        if readme:
            # Truncate readme to avoid hitting context limits too hard
            repos[i]["readme"] = readme[:2000] + "..." if len(readme) > 2000 else readme
        else:
            repos[i]["readme"] = "No README found."

    return {
        "user": user_info,
        "top_repositories": repos
    }

if __name__ == "__main__":
    # Test block
    async def test():
        username = "tiangolo" # Creator of FastAPI
        print(f"--- Fetching Portfolio for {username} ---")
        data = await get_github_portfolio_data(username)
        if "error" in data:
            print(f"Error: {data['error']}")
        else:
            print(f"User: {data['user']['name']} (@{data['user']['login']})")
            print(f"Bio: {data['user']['bio']}")
            print(f"Repos fetched: {len(data['top_repositories'])}")
            for repo in data['top_repositories']:
                print(f"- {repo['name']} ({repo['stars']} stars): {repo['description']}")
                if 'readme' in repo:
                    print(f"  README length: {len(repo['readme'])}")

    asyncio.run(test())
