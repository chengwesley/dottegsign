import os
import requests
import json
import argparse
import time
from dotenv import load_dotenv

# 引用內部的 get_token 模組進行重試
import get_token

# 加載環境變數
load_dotenv()

def calculate_due_date(days):
    """
    將天數換算為 Unix Timestamp (秒)
    """
    if not days:
        return None
    now = int(time.time())
    # 1天 = 86400秒
    return now + (int(days) * 86400)

def send_task(email, name, unit, start_date, msg=None, due_days=None, cc_email=None, cc_name=None):
    """
    發送點點簽入職任務 (進階功能版)
    """
    user_token = os.getenv("DOTTEDSIGN_USER_TOKEN")
    api_key = user_token if user_token else os.getenv("DOTTEDSIGN_API_KEY")
    api_url = "https://api.dottedsign.com/v1/sign_tasks/quick_create"
    template_id = os.getenv("DOTTEDSIGN_TEMPLATE_ID")

    # 可客製化設定（從 .env 讀取，有預設值）
    stage1_name = os.getenv("DOTTEDSIGN_STAGE1_NAME", "HR")
    task_prefix = os.getenv("DOTTEDSIGN_TASK_PREFIX", "入職確認表")
    field_keys_raw = os.getenv("DOTTEDSIGN_FIELD_KEYS", "name,name_02,unit,unit_02,start_date")
    field_keys = [k.strip() for k in field_keys_raw.split(",")]

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    # 任務全體設定
    task_setting = {}
    if msg:
        task_setting["message"] = msg

    # 開啟擁有者通知權限，對催簽功能至關重要
    task_setting["owner_informable"] = True

    due_ts = calculate_due_date(due_days)
    if due_ts:
        task_setting["due_date"] = due_ts

    if cc_email:
        task_setting["cc_infos"] = [{"email": cc_email, "name": cc_name or "CC Recipient"}]

    # 欄位預填設定 — 依 DOTTEDSIGN_FIELD_KEYS 動態產生
    field_map = {"name": name, "name_02": name, "unit": unit, "unit_02": unit, "start_date": start_date}
    field_settings = [
        {"search_key": k, "options": {"default": field_map.get(k, "")}}
        for k in field_keys if k in field_map
    ]

    payload = {
        "template_id": int(template_id),
        "file_name": f"{task_prefix}_{name}",
        "start": True,
        "task_setting": task_setting,
        "stages": [
            {
                "email": email,
                "name": stage1_name,
                "field_settings": field_settings,
                "stage_setting": {"informable": True}
            },
            {
                "email": email,
                "name": name,
                "field_settings": [],
                "stage_setting": {"informable": True}
            }
        ]
    }

    response = requests.post(api_url, headers=headers, data=json.dumps(payload))
    return response

def main():
    parser = argparse.ArgumentParser(description="DottedSign Recruitment Task Automator (Advanced)")
    # 必填參數
    parser.add_argument("email", help="Signer's email address")
    parser.add_argument("name", help="Signer's full name")
    parser.add_argument("unit", help="Signer's department/unit")
    parser.add_argument("date", help="Start date (YYYY-MM-DD)")
    
    # 選填參數
    parser.add_argument("--msg", help="Custom message for signers", default=os.getenv("DOTTEDSIGN_DEFAULT_MSG", "請協助完成簽署確認。"))
    parser.add_argument("--days", help="Due date (how many days from now)", type=int)
    parser.add_argument("--cc_email", help="CC recipient email")
    parser.add_argument("--cc_name", help="CC recipient name")
    
    args = parser.parse_args()

    print(f"🚀 準備發送進階任務給: {args.name} ({args.email})...")
    if args.days:
        print(f"⏰ 截止日期設定為 {args.days} 天後。")
    
    res = send_task(
        args.email, args.name, args.unit, args.date, 
        msg=args.msg, due_days=args.days, 
        cc_email=args.cc_email, cc_name=args.cc_name
    )
    
    # 處理 Token 過期重試
    if res.status_code == 400 and "invalid_token" in res.text:
        print("🔄 Token 已經失效，正在自動刷新認證...")
        new_token = get_token.get_new_token()
        if new_token:
            os.environ["DOTTEDSIGN_API_KEY"] = new_token 
            res = send_task(
                args.email, args.name, args.unit, args.date, 
                msg=args.msg, due_days=args.days, 
                cc_email=args.cc_email, cc_name=args.cc_name
            )

    if res.status_code in [200, 201]:
        task_id = res.json().get("data", {}).get("task_id")
        print(f"✅ 成功！任務 ID: {task_id}")
    else:
        print(f"❌ 失敗 ({res.status_code}): {res.text}")

if __name__ == "__main__":
    main()
