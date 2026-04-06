#!/usr/bin/env python3
"""
DottedSign 合規報表匯出 (Compliance Report Export)
====================================================
掃描指定時間範圍內所有已完成的任務，逐一取得稽核軌跡，匯出彙總報表。

Usage:
  python3 export_compliance_report.py --from 2026-01-01 --to 2026-03-31
  python3 export_compliance_report.py --from 2026-04-01 --to 2026-04-06 --output ./compliance_reports/
  python3 export_compliance_report.py --status completed --format json
"""

import os
import sys
import csv
import json
import argparse
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
from api_client import DottedSignClient, DottedSignAPIError
from get_audit_trail import get_audit_trail, format_timestamp


def fetch_all_tasks(client, status="completed", per_page=20):
    """取得所有指定狀態的任務（自動分頁）"""
    all_tasks = []
    page = 1
    while True:
        data = client.get("/sign_tasks/list", params={
            "status": status,
            "per_page": per_page,
            "page": page,
            "order_by": "desc",
        })
        tasks = data.get("data", {}).get("tasks", [])
        all_tasks.extend(tasks)
        total_pages = data.get("data", {}).get("total_pages", 1)
        client.log(f"  📄 已取得 {len(all_tasks)} 筆任務 (第 {page}/{total_pages} 頁)")
        if page >= total_pages:
            break
        page += 1
    return all_tasks


def filter_by_date(tasks, date_from=None, date_to=None):
    """根據建立時間篩選任務"""
    filtered = []
    for t in tasks:
        created = t.get("created_at")
        if not created:
            continue
        # created_at 可能是 timestamp 或 ISO 格式字串
        if isinstance(created, (int, float)):
            ts = created
        else:
            try:
                ts = datetime.fromisoformat(str(created).replace("Z", "+00:00")).timestamp()
            except ValueError:
                continue

        if date_from and ts < date_from.timestamp():
            continue
        if date_to and ts > date_to.timestamp() + 86400:  # 包含 to 當天
            continue
        filtered.append(t)
    return filtered


def export_report(tasks_with_trails, output_dir):
    """匯出 CSV + JSON 報表"""
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")

    # ── JSON 報表 ──
    json_path = os.path.join(output_dir, f"compliance_report_{timestamp}.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(tasks_with_trails, f, ensure_ascii=False, indent=2)

    # ── CSV 報表（扁平化）──
    csv_path = os.path.join(output_dir, f"compliance_report_{timestamp}.csv")
    rows = []
    for item in tasks_with_trails:
        task = item["task"]
        for event in item["audit_trail"]:
            rows.append({
                "task_id": task.get("task_id"),
                "file_name": task.get("file_name"),
                "task_status": task.get("status"),
                "task_created_at": task.get("created_at"),
                "event_action": event.get("action_name"),
                "event_email": event.get("email"),
                "event_role": event.get("role"),
                "event_client": event.get("client"),
                "event_ip": event.get("ip_address"),
                "event_user_agent": event.get("user_agent"),
                "event_timestamp": format_timestamp(event.get("created_at")),
                "event_reason": (event.get("other_info") or {}).get("reason", ""),
            })

    if rows:
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)

    return json_path, csv_path, len(rows)


def main():
    parser = argparse.ArgumentParser(description="匯出 DottedSign 合規報表")
    parser.add_argument("--from", dest="date_from", help="起始日期 (YYYY-MM-DD)")
    parser.add_argument("--to", dest="date_to", help="結束日期 (YYYY-MM-DD)")
    parser.add_argument("--status", default="completed", help="任務狀態篩選 (預設: completed)")
    parser.add_argument("--output", "-o", default="./compliance_reports/", help="輸出目錄")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    client = DottedSignClient(dry_run=args.dry_run, json_output=(args.format == "json"))

    # 解析日期範圍
    date_from = datetime.strptime(args.date_from, "%Y-%m-%d") if args.date_from else None
    date_to = datetime.strptime(args.date_to, "%Y-%m-%d") if args.date_to else None

    try:
        # Step 1: 取得所有任務
        client.log(f"\n📡 正在掃描所有 [{args.status}] 任務...")
        tasks = fetch_all_tasks(client, status=args.status)

        # Step 2: 篩選日期範圍
        if date_from or date_to:
            tasks = filter_by_date(tasks, date_from, date_to)
            client.log(f"  📅 日期範圍篩選後：{len(tasks)} 筆")

        if not tasks:
            client.log("📭 無符合條件的任務。")
            return

        # Step 3: 逐一取得稽核軌跡
        client.log(f"\n🔍 正在取得 {len(tasks)} 筆任務的稽核軌跡...")
        results = []
        for i, task in enumerate(tasks, 1):
            tid = task.get("task_id")
            name = task.get("file_name", "Untitled")
            client.log(f"  [{i}/{len(tasks)}] #{tid} {name}")
            try:
                trail = get_audit_trail(client, tid)
                results.append({"task": task, "audit_trail": trail})
            except DottedSignAPIError as e:
                client.log(f"    ⚠️  稽核軌跡取得失敗: {e}")
                results.append({"task": task, "audit_trail": [], "error": str(e)})

        # Step 4: 匯出
        json_path, csv_path, total_events = export_report(results, args.output)

        client.log(f"\n{'═' * 60}")
        client.log(f"✅ 合規報表匯出完成！")
        client.log(f"   📊 任務數：{len(results)} 筆")
        client.log(f"   📊 事件數：{total_events} 筆")
        client.log(f"   📁 JSON：{json_path}")
        client.log(f"   📁 CSV ：{csv_path}")
        client.log(f"{'═' * 60}")

        if args.format == "json":
            print(json.dumps({
                "tasks_count": len(results),
                "events_count": total_events,
                "json_path": json_path,
                "csv_path": csv_path,
            }, ensure_ascii=False, indent=2))

    except DottedSignAPIError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
