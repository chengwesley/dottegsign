import os
import requests
import argparse
from dotenv import load_dotenv

load_dotenv()


def check_resend_permission(task_id, headers):
    """
    先透過 Get Task API 檢查 access_info.resend 是否為 True。
    參考: https://developer.dottedsign.com/reference/getsigntask
    """
    url = "https://api.dottedsign.com/v1/sign_tasks"
    resp = requests.get(url, headers=headers, params={"task_id": int(task_id)})

    if resp.status_code != 200:
        print(f"⚠️ 無法查詢任務 #{task_id} 狀態: {resp.text}")
        return False, None

    data = resp.json().get("data", {})
    access_info = data.get("access_info", {})
    can_resend = access_info.get("resend", False)

    return can_resend, data


def resend_reminder(task_id):
    """
    對指定任務中尚未簽署的人員重發通知信。
    需要代表「使用者身分」的 Token (Authorization Code Flow) 才能繞過 403 限制。
    """
    # 優先使用 User Token，如果沒有則使用預設 API Key
    user_token = os.getenv("DOTTEDSIGN_USER_TOKEN")
    api_key = user_token if user_token else os.getenv("DOTTEDSIGN_API_KEY")
    
    identity_type = "User Identity (OAuth Flow)" if user_token else "App Identity (Client Credentials)"
    
    url = "https://api.dottedsign.com/v1/sign_tasks/resend"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    # Step 1: 預先檢查權限
    print(f"🔍 檢查任務 #{task_id} 的催簽權限...")
    print(f"   目前身分: {identity_type}")
    
    can_resend, task_data = check_resend_permission(task_id, headers)

    if task_data:
        status = task_data.get("status", "unknown")
        file_name = task_data.get("file_name", "Untitled")
        print(f"   任務: {file_name} | 狀態: {status}")

    if not can_resend:
        print(f"🚫 任務 #{task_id} 的 access_info.resend = false")
        if not user_token:
            print("   👉 檢測到您正在使用 'App Identity'。")
            print("      請先執行 `python3 .agent/skills/dottedsign_automation/scripts/get_user_token.py` 取得使用者權限。")
        else:
            print("   👉 即使使用了 User Token 仍無權限。請確認該任務是否確實由該 User 擁有。")
        return False

    # Step 2: 發送催簽
    payload = {
        "task_id": int(task_id)
    }

    print(f"📬 正在對任務 #{task_id} 的未簽署者重發通知...")
    response = requests.post(url, headers=headers, json=payload)

    if response.status_code in [200, 201]:
        print(f"✅ 提醒已發送！任務 #{task_id} 的待簽人員將收到通知信。")
        return True
    else:
        print(f"❌ 提醒發送失敗 ({response.status_code}): {response.text}")
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="重發 DottedSign 簽署提醒")
    parser.add_argument("task_id", type=int, help="任務 ID")

    args = parser.parse_args()
    resend_reminder(args.task_id)
