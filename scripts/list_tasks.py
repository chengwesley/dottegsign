import os
import requests
import json
import argparse
from dotenv import load_dotenv

load_dotenv()

def list_tasks(status=None, per_page=10, page=1):
    """
    List DottedSign tasks with filtering and pagination.
    """
    api_key = os.getenv("DOTTEDSIGN_API_KEY")
    url = "https://api.dottedsign.com/v1/sign_tasks/list"
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json"
    }

    params = {
        "per_page": per_page,
        "page": page,
        "order_by": "desc"
    }
    
    if status:
        params["status"] = status

    print(f"📡 Requesting task list (Status: {status or 'all'}, Page: {page})...")
    response = requests.get(url, headers=headers, params=params)
    
    if response.status_code == 200:
        data = response.json().get("data", {})
        tasks = data.get("tasks", [])
        total = data.get("total_count", 0)
        
        if not tasks:
            print("📭 No tasks found.")
        else:
            print(f"✅ Found {len(tasks)} tasks (Total: {total}):")
            print("-" * 60)
            for task in tasks:
                task_id = task.get("task_id")
                name = task.get("file_name", "Untitled")
                status_str = task.get("status")
                created = task.get("created_at")
                print(f"[{status_str.upper()}] ID: {task_id} | Name: {name} | Created: {created}")
            print("-" * 60)
            print(f"Page {page}/{data.get('total_pages', 1)}")
    else:
        print(f"❌ Failed to list tasks: {response.text}")


def get_task_detail(task_id):
    """
    查詢單一任務的詳細狀態，包含各 Stage 的簽署進度。
    """
    api_key = os.getenv("DOTTEDSIGN_API_KEY")
    url = "https://api.dottedsign.com/v1/sign_tasks"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json"
    }

    params = {"task_id": int(task_id)}

    print(f"📡 查詢任務 #{task_id} 的詳細狀態...")
    response = requests.get(url, headers=headers, params=params)

    if response.status_code == 200:
        data = response.json().get("data", {})
        file_name = data.get("file_name", "Untitled")
        status = data.get("status", "unknown")
        created = data.get("created_at", "N/A")
        stages = data.get("details", [])

        print(f"✅ 任務名稱: {file_name}")
        print(f"   整體狀態: {status.upper()}")
        print(f"   建立時間: {created}")

        if stages:
            print(f"\n👥 簽署進度 ({len(stages)} 位):")
            print("-" * 60)
            for i, stage in enumerate(stages):
                s_name = stage.get("name", "N/A")
                s_email = stage.get("email", "N/A")
                s_status = stage.get("status", "unknown")
                s_signed_at = stage.get("signed_at", "")
                signed_info = f" (Signed: {s_signed_at})" if s_signed_at else ""
                # Map status to icons
                if s_status in ("signed", "done", "completed"):
                    icon = "✅"
                elif s_status in ("processing",):
                    icon = "✍️"
                elif s_status in ("sent",):
                    icon = "📨"
                else:
                    icon = "⏳"
                print(f"  {icon} Stage {i}: {s_name} <{s_email}> — {s_status.upper()}{signed_info}")
            print("-" * 60)
        return data
    else:
        print(f"❌ 查詢失敗 ({response.status_code}): {response.text}")
        return None

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="List DottedSign tasks or query a single task.")
    parser.add_argument("--task_id", type=int, help="查詢單一任務的詳細狀態")
    parser.add_argument("--status", help="Filter by status (waiting, completed, etc.)")
    parser.add_argument("--per_page", type=int, default=10, help="Items per page")
    parser.add_argument("--page", type=int, default=1, help="Page number")
    
    args = parser.parse_args()
    
    if args.task_id:
        get_task_detail(args.task_id)
    else:
        list_tasks(args.status, args.per_page, args.page)
