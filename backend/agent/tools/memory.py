import json
import os
from datetime import datetime

# Path to the memory bank file
MEMORY_FILE = os.path.join(os.path.dirname(__file__), "..", "..", "memory_bank", "career_history.json")

def _load_data() -> dict:
    """Helper to load JSON data with basic file locking/safety."""
    if not os.path.exists(MEMORY_FILE):
        return {}
    
    try:
        with open(MEMORY_FILE, "r") as f:
            # Note: For production-grade concurrent access, 
            # we'd use msvcrt (Windows) or fcntl (Unix) here.
            # For this MVP, we'll use a standard read.
            content = f.read()
            return json.loads(content) if content else {}
    except (json.JSONDecodeError, FileNotFoundError):
        return {}

def _save_data(data: dict) -> bool:
    """Helper to save JSON data."""
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
        
        with open(MEMORY_FILE, "w") as f:
            # In a real environment, we would use flock or similar.
            json.dump(data, f, indent=4)
        return True
    except Exception as e:
        print(f"[ERROR] Failed to save memory: {e}")
        return False

def read_github_history(github_username: str) -> dict | None:
    """
    Reads a user's previous review data from the memory bank.
    """
    data = _load_data()
    return data.get(github_username.lower())

def save_github_review(github_username: str, target_job: str, score: int, missing_projects: list, advice: list) -> bool:
    """
    Saves or updates the user's review data in the memory bank.
    """
    data = _load_data()
    username_key = github_username.lower()
    
    current_entry = data.get(username_key, {
        "review_count": 0,
        "last_reviewed": "",
        "previous_score": 0,
        "current_score": 0,
        "target_job": "",
        "missing_projects": [],
        "advice_given": []
    })
    
    # Update fields
    current_entry["review_count"] += 1
    current_entry["last_reviewed"] = datetime.utcnow().isoformat() + "Z"
    current_entry["previous_score"] = current_entry["current_score"]
    current_entry["current_score"] = score
    current_entry["target_job"] = target_job
    current_entry["missing_projects"] = missing_projects[:3]
    current_entry["advice_given"] = advice
    
    data[username_key] = current_entry
    
    return _save_data(data)

def get_all_reviewed_users() -> list:
    """
    Returns a list of all GitHub usernames that have been reviewed.
    """
    data = _load_data()
    return list(data.keys())

if __name__ == "__main__":
    # Test Block
    print("--- Testing Memory System ---")
    test_user = "test-github-user"
    test_job = "Senior Backend Engineer"
    test_score = 75
    test_missing = ["Distributed Systems Project", "Open Source Contribution"]
    test_advice = [
        "Create a project demonstrating microservices orchestration.",
        "Contribute to a major Python library like FastAPI or Pydantic."
    ]
    
    print(f"Saving test review for: {test_user}")
    success = save_github_review(test_user, test_job, test_score, test_missing, test_advice)
    
    if success:
        print("Save successful!")
        history = read_github_history(test_user)
        if history:
            print(f"Read successful! Review Count: {history['review_count']}")
            print(f"Last Reviewed: {history['last_reviewed']}")
            print(f"Score: {history['current_score']} (Prev: {history['previous_score']})")
        else:
            print("Error: Could not read back history.")
    else:
        print("Error: Save failed.")
