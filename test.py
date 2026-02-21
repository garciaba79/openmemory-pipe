# qdrant_mem0_test.py
# Quick script to check memory count and most recent memories in your local Qdrant
# Make sure requests is installed: pip install requests
# Run with: python test.py

import requests
import json
from datetime import datetime

QDRANT_URL = "http://localhost:6333"
COLLECTION_NAME = "openmemory"
USER_ID = "garciaba79"


def get_total_count():
    url = f"{QDRANT_URL}/collections/{COLLECTION_NAME}/points/count"
    response = requests.post(url, json={})
    if response.status_code != 200:
        print(f"Error getting count: {response.status_code} - {response.text}")
        return None
    data = response.json()
    return data.get("result", {}).get("count", 0)


def get_recent_memories(limit=10):
    url = f"{QDRANT_URL}/collections/{COLLECTION_NAME}/points/scroll"
    payload = {
        "filter": {
            "must": [{"key": "user_id", "match": {"value": USER_ID}}]
        },
        "limit": limit,
        "with_payload": True,
        "with_vector": False
    }
    response = requests.post(url, json=payload)
    if response.status_code != 200:
        print(f"Error scrolling points: {response.status_code} - {response.text}")
        return []

    data = response.json()
    points = data.get("result", {}).get("points", [])
    
    # Sort by created_at descending (newest first)
    sorted_points = sorted(
        points,
        key=lambda p: p["payload"].get("created_at", "1970-01-01"),
        reverse=True
    )
    
    return sorted_points


def main():
    print(f"Checking Qdrant collection: {COLLECTION_NAME}")
    print(f"User: {USER_ID}\n")

    # Total count
    count = get_total_count()
    if count is not None:
        print(f"Total memories in collection: {count}")
    
    # Recent memories
    print(f"\nMost recent {5} memories (newest first):")
    print("-" * 60)
    
    memories = get_recent_memories(limit=5)
    if not memories:
        print("No memories found for this user (or error occurred).")
        return
    
    for i, point in enumerate(memories, 1):
        payload = point["payload"]
        created = payload.get("created_at", "unknown")
        role = payload.get("role", "unknown")
        text = payload.get("data", payload.get("text", "No content"))
        
        # Clean up timestamp if present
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