#!/usr/bin/env python3
"""
DottedSign 公開表單建立 (Create Public Form)
===============================================
基於現有範本建立公開表單（一路連結，不限人數簽收）。

Usage:
  python3 create_public_form.py --template-id 35340 --name "員工手冊簽收"
  python3 create_public_form.py --template-id 35340 --name "活動同意書" --goal-num 100
  python3 create_public_form.py --template-id 35340 --name "NDA" --end-at 2026-12-31
  python3 create_public_form.py --template-id 35340 --name "Test" --dry-run

API: POST /v1/public_forms
Scope: public_forms.general.write
Plan: pro, business, enterprise
"""

import os
import sys
import json
import argparse
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
from api_client import DottedSignClient, DottedSignAPIError


def get_template_stages(client, template_id):
    """取得範本的 stage 數量，以正確建構 signer_infos"""
    data = client.get("/templates", params={"template_id": int(template_id)})
    template = data.get("data", {})
    stages = template.get("details", [])
    return len(stages), template.get("file_name", "Unknown")


def create_public_form(client, template_id, form_name, description=None,
                       goal_num=-1, end_at=None, require_name=True, require_email=True):
    """建立公開表單"""
    # 取得範本 stage 數以建構 signer_infos
    num_stages, template_name = get_template_stages(client, template_id)
    client.log(f"📋 範本: {template_name} ({num_stages} 個 stage)")

    # 建構 signer_infos: 第一位必須是 form_signer
    signer_infos = []
    for i in range(num_stages):
        if i == 0:
            # 第一位：公開簽署人
            signer = {
                "signer_type": "form_signer",
                "requisite": {
                    "email": "required",
                },
            }
            if require_name:
                signer["requisite"]["name"] = "required"
            signer_infos.append(signer)
        else:
            # 後續：如果有內部審核人，需指定 email（此處留空讓使用者自行補充）
            client.log(f"  ⚠️  Stage {i+1} 為 normal_signer，需提供 name/email")
            # 預設用帳戶 owner 作為後續審核人
            signer_infos.append({"signer_type": "form_signer"})

    payload = {
        "template_id": int(template_id),
        "form_name": form_name,
        "signer_infos": signer_infos,
        "goal_num": goal_num,
    }

    if description:
        payload["description"] = description

    if end_at:
        if isinstance(end_at, str):
            end_ts = int(datetime.strptime(end_at, "%Y-%m-%d").timestamp())
        else:
            end_ts = int(end_at)
        payload["end_at"] = end_ts

    client.log(f"\n📤 建立公開表單: {form_name}")
    result = client.post("/public_forms", payload=payload)

    form_id = result.get("data", {}).get("form_id")
    if form_id:
        client.log(f"✅ 公開表單建立成功！Form ID: {form_id}")
        # 嘗試取得分享連結
        try:
            form_data = client.get("/public_forms", params={"form_id": form_id})
            share_link = form_data.get("data", {}).get("share_link", "")
            if share_link:
                client.log(f"🔗 分享連結: {share_link}")
        except Exception:
            pass
    return result


def main():
    parser = argparse.ArgumentParser(description="建立 DottedSign 公開表單")
    parser.add_argument("--template-id", type=int, required=True, help="範本 ID")
    parser.add_argument("--name", required=True, help="表單名稱")
    parser.add_argument("--description", help="表單說明")
    parser.add_argument("--goal-num", type=int, default=-1, help="目標簽收人數 (-1=不限)")
    parser.add_argument("--end-at", help="表單截止日期 (YYYY-MM-DD)")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    client = DottedSignClient(dry_run=args.dry_run, json_output=(args.format == "json"))

    try:
        result = create_public_form(
            client,
            template_id=args.template_id,
            form_name=args.name,
            description=args.description,
            goal_num=args.goal_num,
            end_at=args.end_at,
        )
        if args.format == "json":
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except DottedSignAPIError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
