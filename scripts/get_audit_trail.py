#!/usr/bin/env python3
"""
DottedSign 稽核軌跡查詢 (Audit Trail)
=======================================
取得單一任務的完整稽核軌跡，含簽署時間、IP、裝置等資訊。

Usage:
  python3 get_audit_trail.py <TASK_ID>
  python3 get_audit_trail.py <TASK_ID> --format json
  python3 get_audit_trail.py <TASK_ID> --output ./audit_trail.json
"""

import os
import sys
import json
import argparse
from datetime import datetime

# 確保可以 import 同目錄模組
sys.path.insert(0, os.path.dirname(__file__))
from api_client import DottedSignClient, DottedSignAPIError


def get_audit_trail(client, task_id, per_page=20):
    """取得任務的所有稽核事件（自動分頁）"""
    all_events = []
    page = 1
    while True:
        data = client.get("/sign_tasks/audit_trails", params={
            "task_id": int(task_id),
            "page": page,
            "per_page": per_page,
        })
        events = data.get("data", {}).get("events", [])
        all_events.extend(events)
        total_pages = data.get("data", {}).get("total_pages", 1)
        if page >= total_pages:
            break
        page += 1
    return all_events


def format_timestamp(ts):
    """Unix timestamp → 人類可讀時間"""
    if not ts:
        return "N/A"
    try:
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OSError):
        return str(ts)


ACTION_ICONS = {
    "created": "📄", "sent": "📨", "viewed": "👀", "signed": "✅",
    "confirmed": "🔒", "declined": "❌", "voided": "🚫",
    "edited": "✏️", "file_consented": "📋",
    "signer_changed": "🔄", "signer_change_requested": "🔃",
}


def display_audit_trail(events, task_id):
    """表格化顯示稽核軌跡"""
    print(f"\n📋 任務 #{task_id} 稽核軌跡 ({len(events)} 筆事件)")
    print("═" * 90)
    print(f"  {'時間':<20} {'動作':<22} {'角色/Email':<28} {'來源':<8} {'IP':<15}")
    print("─" * 90)
    for e in events:
        icon = ACTION_ICONS.get(e.get("action_name", ""), "•")
        ts = format_timestamp(e.get("created_at"))
        action = f"{icon} {e.get('action_name', 'N/A')}"
        who = e.get("email") or e.get("role") or "N/A"
        client = e.get("client", "N/A")
        ip = e.get("ip_address", "N/A")
        print(f"  {ts:<20} {action:<22} {who:<28} {client:<8} {ip:<15}")

        # 顯示附加資訊（拒絕原因等）
        other = e.get("other_info", {})
        if other.get("reason"):
            print(f"  {'':>20} └─ 原因: {other['reason']}")
        if other.get("message"):
            print(f"  {'':>20} └─ 訊息: {other['message']}")

    print("═" * 90)


def main():
    parser = argparse.ArgumentParser(description="查詢 DottedSign 任務稽核軌跡")
    parser.add_argument("task_id", type=int, help="任務 ID")
    parser.add_argument("--output", "-o", help="儲存 JSON 結果至指定檔案")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="輸出格式")
    parser.add_argument("--dry-run", action="store_true", help="模擬執行")
    args = parser.parse_args()

    client = DottedSignClient(
        dry_run=args.dry_run,
        json_output=(args.format == "json"),
    )

    try:
        events = get_audit_trail(client, args.task_id)

        if args.format == "json":
            result = {"task_id": args.task_id, "total_events": len(events), "events": events}
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            display_audit_trail(events, args.task_id)

        if args.output:
            result = {"task_id": args.task_id, "total_events": len(events), "events": events}
            os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
            with open(args.output, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"\n💾 已儲存至 {args.output}")

    except DottedSignAPIError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
