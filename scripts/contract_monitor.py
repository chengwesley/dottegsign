#!/usr/bin/env python3
"""
DottedSign 合約到期預警 (Contract Expiry Monitor)
====================================================
掃描所有任務的 metadata 與截止日，識別即將到期或已到期的合約。

Usage:
  python3 contract_monitor.py                        # 預設 30 天預警
  python3 contract_monitor.py --alert-days 60         # 60 天預警
  python3 contract_monitor.py --format json           # JSON 輸出
"""

import os
import sys
import json
import argparse
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from api_client import DottedSignClient, DottedSignAPIError


def scan_tasks_for_expiry(client, alert_days=30):
    """掃描所有 completed 任務，檢查到期狀態"""
    alerts = {"expired": [], "expiring_soon": [], "healthy": []}
    now = datetime.now()
    alert_cutoff = now + timedelta(days=alert_days)

    # 取得所有 completed 任務
    all_tasks = []
    page = 1
    while True:
        data = client.get("/sign_tasks/list", params={
            "status": "completed",
            "per_page": 20,
            "page": page,
        })
        tasks = data.get("data", {}).get("tasks", [])
        all_tasks.extend(tasks)
        total_pages = data.get("data", {}).get("total_pages", 1)
        if page >= total_pages:
            break
        page += 1

    client.log(f"📊 掃描 {len(all_tasks)} 筆已完成的合約...")

    for task in all_tasks:
        tid = task.get("task_id")
        name = task.get("file_name", "Untitled")
        metadata = task.get("metadata", {}) or {}

        # 嘗試從 metadata 提取到期日
        expiry_date = None
        expiry_source = None

        for key in ("expiry_date", "renewal_date", "end_date", "contract_end", "due_date"):
            val = metadata.get(key)
            if val:
                try:
                    expiry_date = datetime.strptime(str(val), "%Y-%m-%d")
                    expiry_source = f"metadata.{key}"
                    break
                except ValueError:
                    try:
                        expiry_date = datetime.fromtimestamp(int(val))
                        expiry_source = f"metadata.{key}"
                        break
                    except (ValueError, OSError):
                        continue

        # 如果 metadata 無到期日，檢查 task_setting 的 deadline
        if not expiry_date:
            # 嘗試取得任務詳情中的 deadline
            deadline = task.get("deadline") or task.get("due_date")
            if deadline and isinstance(deadline, (int, float)) and deadline > 0:
                try:
                    expiry_date = datetime.fromtimestamp(deadline)
                    expiry_source = "task.deadline"
                except (ValueError, OSError):
                    pass

        if not expiry_date:
            continue  # 無法判斷到期日的任務跳過

        # 分類
        entry = {
            "task_id": tid,
            "file_name": name,
            "expiry_date": expiry_date.strftime("%Y-%m-%d"),
            "expiry_source": expiry_source,
            "days_remaining": (expiry_date - now).days,
            "metadata": metadata,
        }

        if expiry_date < now:
            entry["status"] = "EXPIRED"
            alerts["expired"].append(entry)
        elif expiry_date <= alert_cutoff:
            entry["status"] = "EXPIRING_SOON"
            alerts["expiring_soon"].append(entry)
        else:
            entry["status"] = "HEALTHY"
            alerts["healthy"].append(entry)

    return alerts


def display_alerts(alerts, alert_days):
    """表格化顯示預警結果"""
    expired = alerts["expired"]
    expiring = alerts["expiring_soon"]
    healthy = alerts["healthy"]

    print(f"\n{'═' * 70}")
    print(f"📋 合約到期預警報告 (預警窗口: {alert_days} 天)")
    print(f"{'═' * 70}")

    if expired:
        print(f"\n🔴 已到期 ({len(expired)} 筆)")
        print(f"  {'Task ID':<12} {'到期日':<12} {'過期天數':<10} {'合約名稱'}")
        print(f"  {'─' * 60}")
        for e in sorted(expired, key=lambda x: x["days_remaining"]):
            print(f"  #{e['task_id']:<10} {e['expiry_date']:<12} {abs(e['days_remaining']):>5} 天   {e['file_name']}")

    if expiring:
        print(f"\n🟡 即將到期 ({len(expiring)} 筆)")
        print(f"  {'Task ID':<12} {'到期日':<12} {'剩餘天數':<10} {'合約名稱'}")
        print(f"  {'─' * 60}")
        for e in sorted(expiring, key=lambda x: x["days_remaining"]):
            print(f"  #{e['task_id']:<10} {e['expiry_date']:<12} {e['days_remaining']:>5} 天   {e['file_name']}")

    if not expired and not expiring:
        print(f"\n🟢 太好了！{alert_days} 天內沒有合約即將到期。")

    total_monitored = len(expired) + len(expiring) + len(healthy)
    print(f"\n{'─' * 70}")
    print(f"  📊 監控總數: {total_monitored} | 🔴 已到期: {len(expired)} | 🟡 即將到期: {len(expiring)} | 🟢 正常: {len(healthy)}")
    print(f"{'═' * 70}")


def main():
    parser = argparse.ArgumentParser(description="DottedSign 合約到期預警")
    parser.add_argument("--alert-days", type=int, default=30, help="預警天數窗口 (預設: 30)")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    client = DottedSignClient(dry_run=args.dry_run, json_output=(args.format == "json"))

    try:
        alerts = scan_tasks_for_expiry(client, alert_days=args.alert_days)

        if args.format == "json":
            print(json.dumps(alerts, ensure_ascii=False, indent=2))
        else:
            display_alerts(alerts, args.alert_days)

    except DottedSignAPIError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
