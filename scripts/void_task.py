import os
import requests
import json
import time
import argparse
from dotenv import load_dotenv

load_dotenv()

def void_task(task_id):
    """
    Void a single DottedSign task.
    """
    api_key = os.getenv("DOTTEDSIGN_API_KEY")
    url = "https://api.dottedsign.com/v1/sign_tasks/void"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    payload = {
        "task_id": int(task_id)
    }

    print(f"🚫 Voiding task ID: {task_id}...")
    response = requests.post(url, headers=headers, json=payload)
    
    if response.status_code in [200, 201]:
        print(f"✅ Successfully voided task: {task_id}")
        return True
    else:
        print(f"❌ Failed to void task: {response.text}")
        return False

def void_all_waiting():
    """
    Void all tasks in 'waiting' status.
    """
    api_key = os.getenv("DOTTEDSIGN_API_KEY")
    list_url = "https://api.dottedsign.com/v1/sign_tasks/list"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json"
    }

    total_voided = 0
    print("📡 Scanning for 'waiting' tasks to void...")

    while True:
        params = {"per_page": 20, "status": "waiting"}
        r_list = requests.get(list_url, headers=headers, params=params)
        tasks = r_list.json().get("data", {}).get("tasks", [])
        
        if not tasks:
            print(f"🏁 Done! Total tasks voided: {total_voided}")
            break

        print(f"📦 Found {len(tasks)} tasks, batching void operation...")
        for t in tasks:
            if void_task(t['task_id']):
                total_voided += 1
            time.sleep(0.5) # Prevent rate limit
        
        time.sleep(1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Void DottedSign tasks.")
    parser.add_argument("task_id", nargs="?", help="Task ID to void (optional if --all is used)")
    parser.add_argument("--all", action="store_true", help="Void all waiting tasks")
    
    args = parser.parse_args()
    
    if args.all:
        void_all_waiting()
    elif args.task_id:
        void_task(args.task_id)
    else:
        parser.print_help()
