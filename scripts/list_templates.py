import os
import requests
import argparse
from dotenv import load_dotenv

load_dotenv()


def list_templates(per_page=20, page=1):
    """
    列出帳戶中所有可用的範本 (Templates)。
    """
    api_key = os.getenv("DOTTEDSIGN_API_KEY")
    url = "https://api.dottedsign.com/v1/templates/list"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json"
    }

    params = {
        "per_page": per_page,
        "page": page
    }

    print(f"📡 正在取得範本列表 (Page: {page})...")
    response = requests.get(url, headers=headers, params=params)

    if response.status_code == 200:
        data = response.json().get("data", {})
        templates = data.get("templates", [])
        total = data.get("total_count", 0)

        if not templates:
            print("📭 目前沒有任何範本。")
            return []

        print(f"✅ 找到 {len(templates)} 個範本 (共 {total} 個):")
        print("-" * 70)
        for t in templates:
            tid = t.get("template_id")
            name = t.get("file_name", "Untitled")
            created = t.get("created_at", "N/A")
            print(f"  📄 ID: {tid:>6} | {name} | Created: {created}")
        print("-" * 70)
        print(f"Page {page}/{data.get('total_pages', 1)}")
        return templates
    else:
        print(f"❌ 取得範本列表失敗 ({response.status_code}): {response.text}")
        return []


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="列出所有 DottedSign 範本")
    parser.add_argument("--per_page", type=int, default=20, help="每頁數量")
    parser.add_argument("--page", type=int, default=1, help="頁碼")

    args = parser.parse_args()
    list_templates(args.per_page, args.page)
