import requests
import json
from datetime import datetime

QDRANT_URL = "http://localhost:6333"
COLLECTION_NAME = "openmemory"
USER_ID = "garciaba79"

def check_collection_exists():
    """Checks if the collection exists before querying."""
    url = f"{QDRANT_URL}/collections/{COLLECTION_NAME}"
    try:
        response = requests.get(url)
        return response.status_code == 200
    except requests.exceptions.ConnectionError:
        print(f"Error: Could not connect to Qdrant at {QDRANT_URL}. Is the container running?")
        return False

def get_total_count():
    url = f"{QDRANT_URL}/collections/{COLLECTION_NAME}/points/count"
    try:
        response = requests.post(url, json={})
        if response.status_code == 404:
            return 0
        if response.status_code != 200:
            print(f"Error getting count: {response.status_code}")
            return None
        return response.json().get("result", {}).get("count", 0)
    except:
        return None

def get_recent_memories(limit=10):
    url = f"{QDRANT_URL}/collections/{COLLECTION_NAME}/points/scroll"
    payload = {
        "filter": {"must": [{"key": "user_id", "match": {"value": USER_ID}}]},
        "limit": limit,
        "with_payload": True,
        "with_vector": False
    }
    try:
        response = requests.post(url, json=payload)
        if response.status_code == 404:
            return []
        if response.status_code != 200:
            return []
        return response.json().get("result", {}).get("points", [])
    except:
        return []

def main():
    print(f"\nQdrant Memory Inspector")
    print(f"Checking Qdrant collection: {COLLECTION_NAME}")
    print(f"User: {USER_ID}")

    # 1. Check if collection exists
    if not check_collection_exists():
        print(f"Collection '{COLLECTION_NAME}' does not exist yet.")
        print("Tip: Run your pipeline or store a memory first to initialize it.")
        return

    # 2. Total count
    count = get_total_count()
    if count is not None:
        print(f"Total memories in collection: {count}")
    
    # 3. Recent memories
    memories = get_recent_memories(limit=5)
    
    if not memories:
        print(f"\nNo memories found for user '{USER_ID}'.")
        return

    print(f"\nMost recent {len(memories)} memories (newest first):")
    print("-" * 60)
    
    # Sort by created_at descending
    memories.sort(key=lambda p: p["payload"].get("created_at", ""), reverse=True)
    
    for i, point in enumerate(memories, 1):
        payload = point["payload"]
        created = payload.get("created_at", "unknown")
        role = payload.get("role", "unknown")
        text = payload.get("data", payload.get("text", "No content"))
        
        try:
            dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            created = dt.strftime("%Y-%m-%d %H:%M:%S")
        except:
            pass
        
        print(f"#{i}  {created}  [{role}]")
        print(text.strip()[:300] + ("..." if len(text) > 300 else ""))
        print("-" * 60)

if __name__ == "__main__":
    main()