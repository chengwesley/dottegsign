#!/usr/bin/env python3
"""
DottedSign 公開表單列表 (List / Get Public Forms)
====================================================
列出所有公開表單或查詢單一表單詳情。

Usage:
  python3 list_public_forms.py                       # 列出所有表單
  python3 list_public_forms.py --form-id 7            # 查詢單一表單
  python3 list_public_forms.py --format json          # JSON 輸出
"""

import os
import sys
import json
import argparse
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
from api_client import DottedSignClient, DottedSignAPIError


STATUS_ICONS = {
    "active": "🟢", "inactive": "🔴", "closed": "⚪",
    "expired": "⏰", "completed": "✅",
}


def list_forms(client, per_page=20):
    """列出所有公開表單"""
    all_forms = []
    page = 1
    while True:
        data = client.get("/public_forms/list", params={
            "per_page": per_page,
            "page": page,
        })
        forms = data.get("data", {}).get("forms", [])
        all_forms.extend(forms)
        total_pages = data.get("data", {}).get("total_pages", 1)
        if page >= total_pages:
            break
        page += 1
    return all_forms


def get_form_detail(client, form_id):
    """取得單一表單詳情"""
    data = client.get("/public_forms", params={"form_id": int(form_id)})
    return data.get("data", {})


def display_forms(forms):
    """表格化顯示表單列表"""
    if not forms:
        print("📭 目前沒有公開表單。")
        return

    print(f"\n📋 公開表單列表 ({len(forms)} 筆)")
    print("═" * 80)
    print(f"  {'ID':<8} {'狀態':<8} {'名稱':<30} {'簽收數':<10} {'建立時間'}")
    print("─" * 80)
    for f in forms:
        fid = f.get("form_id", "N/A")
        status = f.get("status", "unknown")
        icon = STATUS_ICONS.get(status, "•")
        name = f.get("form_name", "Untitled")[:28]
        count = f.get("task_count", 0)
        goal = f.get("goal_num", -1)
        goal_str = f"{count}/{goal}" if goal > 0 else str(count)
        created = f.get("created_at", "N/A")
        if isinstance(created, (int, float)):
            created = datetime.fromtimestamp(created).strftime("%Y-%m-%d")
        print(f"  #{fid:<6} {icon} {status:<5} {name:<30} {goal_str:<10} {created}")

        share_link = f.get("share_link", "")
        if share_link:
            print(f"  {'':>8} 🔗 {share_link}")
    print("═" * 80)


def display_form_detail(form):
    """顯示單一表單詳情"""
    print(f"\n📋 表單詳情")
    print("═" * 60)
    print(f"  ID:       {form.get('form_id')}")
    print(f"  名稱:     {form.get('form_name')}")
    print(f"  說明:     {form.get('description', 'N/A')}")
    print(f"  狀態:     {form.get('status')}")
    print(f"  簽收數:   {form.get('task_count', 0)}")
    goal = form.get("goal_num", -1)
    print(f"  目標數:   {'不限' if goal == -1 else goal}")
    print(f"  建立時間: {form.get('created_at')}")
    share_link = form.get("share_link", "")
    if share_link:
        print(f"  🔗 連結:  {share_link}")
    end_at = form.get("end_at")
    if end_at:
        if isinstance(end_at, (int, float)):
            end_at = datetime.fromtimestamp(end_at).strftime("%Y-%m-%d %H:%M")
        print(f"  截止時間: {end_at}")
    print("═" * 60)


def main():
    parser = argparse.ArgumentParser(description="列出 DottedSign 公開表單")
    parser.add_argument("--form-id", type=int, help="查詢特定表單 ID")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    client = DottedSignClient(dry_run=args.dry_run, json_output=(args.format == "json"))

    try:
        if args.form_id:
            form = get_form_detail(client, args.form_id)
            if args.format == "json":
                print(json.dumps(form, ensure_ascii=False, indent=2))
            else:
                display_form_detail(form)
        else:
            forms = list_forms(client)
            if args.format == "json":
                print(json.dumps(forms, ensure_ascii=False, indent=2))
            else:
                display_forms(forms)
    except DottedSignAPIError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
