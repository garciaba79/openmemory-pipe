import requests
import json
from datetime import datetime

QDRANT_URL = "http://localhost:6333"
COLLECTION_NAME = "openmemory"
USER_ID = "garciaba79"

def check_collection_exists():
    url = f"{QDRANT_URL}/collections/{COLLECTION_NAME}"
    try:
        response = requests.get(url)
        return response.status_code == 200
    except requests.exceptions.ConnectionError:
        print(f"Error: Connection refused. Is Qdrant running at {QDRANT_URL}?")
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

def get_recent_memories(limit=5):
    url = f"{QDRANT_URL}/collections/{COLLECTION_NAME}/points/scroll"
    payload = {
        "filter": {"must": [{"key": "user_id", "match": {"value": USER_ID}}]},
        "limit": limit,
        "with_payload": True,
        "with_vector": False
    }
    try:
        response = requests.post(url, json=payload)
        if response.status_code != 200:
            return []
        return response.json().get("result", {}).get("points", [])
    except:
        return []

def main():
    print(f"\nQdrant JSON Inspector")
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
        print(f"Total memories in collection: {count}\n")
    
    # 3. Recent memories
    memories = get_recent_memories(limit=5)
    
    if not memories:
        print(f"No memories found for user: {USER_ID}")
        return

    # Sort newest first
    memories.sort(key=lambda p: p["payload"].get("created_at", ""), reverse=True)

    for i, point in enumerate(memories, 1):
        print("-" * 40)
        print(f"[Memory #{i} | Point ID: {point['id']}]")
        # This prints the full metadata including created_at, role, and the memory data
        print(json.dumps(point["payload"], indent=2))
        print("-" * 40)

if __name__ == "__main__":
    main()