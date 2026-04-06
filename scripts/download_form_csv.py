#!/usr/bin/env python3
"""
DottedSign 公開表單簽收名單下載 (Download Public Form CSV)
=============================================================
下載公開表單的簽收名單 CSV。

Usage:
  python3 download_form_csv.py <FORM_ID>
  python3 download_form_csv.py <FORM_ID> --output ./forms/
"""

import os
import sys
import argparse

sys.path.insert(0, os.path.dirname(__file__))
from api_client import DottedSignClient, DottedSignAPIError


def download_form_csv(client, form_id, output_dir="./form_reports"):
    """下載公開表單簽收名單 CSV"""
    client.log(f"📥 正在下載表單 #{form_id} 的簽收名單...")

    output_path = os.path.join(output_dir, f"public_form_{form_id}.csv")
    os.makedirs(output_dir, exist_ok=True)

    resp = client._request(
        "GET", "/public_forms/download_csv",
        params={"form_id": int(form_id)},
        accept="text/csv",
        stream=True,
    )

    with open(output_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)

    size_kb = os.path.getsize(output_path) / 1024
    client.log(f"✅ 下載完成 ({size_kb:.1f} KB) → {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="下載 DottedSign 公開表單簽收名單")
    parser.add_argument("form_id", type=int, help="表單 ID")
    parser.add_argument("--output", "-o", default="./form_reports/", help="輸出目錄")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    client = DottedSignClient(dry_run=args.dry_run)

    try:
        path = download_form_csv(client, args.form_id, args.output)
        print(f"\n💾 簽收名單已儲存: {path}")
    except DottedSignAPIError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
