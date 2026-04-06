#!/usr/bin/env python3
"""
DottedSign 批量發送腳本 (Batch Send)
======================================
從 CSV 檔案批量讀取收件人資訊，並呼叫 send_recruitment_task.py 逐筆發送。

CSV 格式（需含標題列）：
  email,name,unit,start_date

使用方式：
  python3 batch_send.py --csv recipients.csv
  python3 batch_send.py --csv recipients.csv --days 7 --dry-run
"""

import subprocess
import sys
import json
import os
import csv
import argparse
from datetime import datetime


def parse_args():
    p = argparse.ArgumentParser(description="DottedSign Batch Send from CSV")
    p.add_argument("--csv", required=True, help="CSV 檔案路徑（含 email, name, unit, start_date 欄位）")
    p.add_argument("--days", type=int, help="截止天數（選填）")
    p.add_argument("--msg", help="自訂任務訊息（選填）")
    p.add_argument("--dry-run", action="store_true", help="模擬執行，列出將發送的名單但不實際送出")
    return p.parse_args()


def main():
    args = parse_args()

    if not os.path.isfile(args.csv):
        print(f"❌ 找不到 CSV 檔案：{args.csv}")
        sys.exit(1)

    with open(args.csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        recipients = list(reader)

    if not recipients:
        print("❌ CSV 檔案為空或格式錯誤，請確認含有 email, name, unit, start_date 欄位。")
        sys.exit(1)

    print(f"批次發送 {len(recipients)} 筆任務... ({datetime.now().strftime('%H:%M:%S')})")
    if args.dry_run:
        print("[DRY-RUN 模式] 不會實際發送\n")
    print("-" * 50)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    script_path = os.path.join(script_dir, "send_recruitment_task.py")
    results = []

    for i, row in enumerate(recipients, 1):
        email = row.get("email", "").strip()
        name = row.get("name", "").strip()
        unit = row.get("unit", "").strip()
        start_date = row.get("start_date", "").strip()

        if not all([email, name, unit, start_date]):
            print(f"[{i:3d}/{len(recipients)}] SKIP | 資料不完整: {row}")
            results.append({"index": i, "name": name, "status": "SKIP", "task_id": None})
            continue

        if args.dry_run:
            print(f"[{i:3d}/{len(recipients)}] DRY-RUN | {name} ({unit}) <{email}> | 到職: {start_date}")
            results.append({"index": i, "name": name, "unit": unit, "status": "DRY-RUN", "task_id": None})
            continue

        cmd = [sys.executable, "-X", "utf8", script_path, email, name, unit, start_date]
        if args.days:
            cmd += ["--days", str(args.days)]
        if args.msg:
            cmd += ["--msg", args.msg]

        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        output = result.stdout.strip() + result.stderr.strip()
        success = result.returncode == 0 and "成功" in output
        task_id = None
        if "任務 ID:" in output:
            task_id = output.split("任務 ID:")[-1].strip()

        status = "OK" if success else "FAIL"
        results.append({"index": i, "name": name, "unit": unit, "status": status, "task_id": task_id})
        print(f"[{i:3d}/{len(recipients)}] {status} | {name} ({unit}) | ID: {task_id or 'N/A'}")

    result_path = os.path.join(script_dir, "batch_result.json")
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    ok_count = sum(1 for r in results if r["status"] == "OK")
    fail_count = sum(1 for r in results if r["status"] == "FAIL")
    print("-" * 50)
    print(f"完成！成功: {ok_count} / 失敗: {fail_count} / 略過: {len(results) - ok_count - fail_count}")
    print(f"結果已儲存至: {result_path}")


if __name__ == "__main__":
    main()
