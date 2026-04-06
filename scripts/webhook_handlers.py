#!/usr/bin/env python3
"""
DottedSign Webhook 事件處理器 (Event Handlers)
================================================
與 webhook_server.py 分離，方便測試與擴充。
"""

import os
import sys
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

EVENT_LOG_PATH = os.path.join(os.path.dirname(__file__), "../../../../webhook_events.json")


def log_event(event_type, task_id, event_data):
    """記錄事件至 JSON 日誌"""
    log_path = os.environ.get("WEBHOOK_LOG_PATH", EVENT_LOG_PATH)
    entry = {
        "timestamp": datetime.now().isoformat(),
        "event_type": event_type,
        "task_id": task_id,
        "data": event_data,
    }

    # 讀取現有日誌
    events = []
    if os.path.exists(log_path):
        try:
            with open(log_path, "r", encoding="utf-8") as f:
                events = json.load(f)
        except (json.JSONDecodeError, IOError):
            events = []

    events.append(entry)

    # 寫回（保留最近 1000 筆）
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(events[-1000:], f, ensure_ascii=False, indent=2)

    return entry


def handle_completed(task_id, event_data):
    """任務完成 → 自動下載 + 歸檔"""
    print(f"✅ [COMPLETED] 任務 #{task_id} 已完成簽署！")
    log_event("task.completed", task_id, event_data)

    # 自動下載
    try:
        from download_archive import download_and_archive
        output_dir = os.environ.get("WEBHOOK_DOWNLOAD_DIR", "./signed_contracts")
        print(f"📥 自動下載並歸檔至 {output_dir}...")
        download_and_archive(task_id, output_dir=output_dir)
    except ImportError:
        print("⚠️  download_archive 模組不可用，跳過自動下載")
    except Exception as e:
        print(f"⚠️  自動下載失敗: {e}")

    return {"action": "auto_download_archive", "task_id": task_id}


def handle_declined(task_id, event_data):
    """任務被拒絕 → 記錄原因"""
    reason = event_data.get("reason", "未提供原因")
    signer = event_data.get("email", "未知")
    print(f"❌ [DECLINED] 任務 #{task_id} 被 {signer} 拒絕！原因: {reason}")
    log_event("task.declined", task_id, event_data)
    return {"action": "logged_decline", "task_id": task_id, "reason": reason}


def handle_expired(task_id, event_data):
    """任務逾期 → 記錄"""
    print(f"⏰ [EXPIRED] 任務 #{task_id} 已逾期！")
    log_event("task.expired", task_id, event_data)

    # 嘗試自動催簽（如有權限）
    try:
        from api_client import DottedSignClient, DottedSignAPIError
        client = DottedSignClient()
        client.post("/sign_tasks/resend", payload={"task_id": int(task_id)})
        print(f"📧 已自動發送催簽提醒")
    except Exception as e:
        print(f"⚠️  自動催簽失敗（可能需要 User Token）: {e}")

    return {"action": "logged_expiry", "task_id": task_id}


def handle_voided(task_id, event_data):
    """任務作廢 → 記錄"""
    print(f"🚫 [VOIDED] 任務 #{task_id} 已被作廢")
    log_event("task.voided", task_id, event_data)
    return {"action": "logged_void", "task_id": task_id}


def handle_stage_signed(task_id, event_data):
    """簽署階段完成 → 記錄進度"""
    signer = event_data.get("email", "未知")
    stage = event_data.get("stage_id", "N/A")
    print(f"✍️  [STAGE_SIGNED] 任務 #{task_id} 的 {signer} 已完成簽署 (Stage: {stage})")
    log_event("stage.signed", task_id, event_data)
    return {"action": "logged_stage_sign", "task_id": task_id}


def handle_stage_declined(task_id, event_data):
    """簽署階段拒絕"""
    signer = event_data.get("email", "未知")
    reason = event_data.get("reason", "未提供原因")
    print(f"❌ [STAGE_DECLINED] 任務 #{task_id} 的 {signer} 拒絕簽署！原因: {reason}")
    log_event("stage.declined", task_id, event_data)
    return {"action": "logged_stage_decline", "task_id": task_id}


# 事件路由表
EVENT_HANDLERS = {
    "task.completed": handle_completed,
    "task.declined": handle_declined,
    "task.expired": handle_expired,
    "task.voided": handle_voided,
    "stage.signed": handle_stage_signed,
    "stage.declined": handle_stage_declined,
}


def dispatch_event(event_type, task_id, event_data):
    """根據事件類型分派到對應的處理器"""
    handler = EVENT_HANDLERS.get(event_type)
    if handler:
        return handler(task_id, event_data)
    else:
        print(f"⚠️  未知事件類型: {event_type} (task #{task_id})")
        log_event(event_type, task_id, event_data)
        return {"action": "logged_unknown", "event_type": event_type, "task_id": task_id}
