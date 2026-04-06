import os
import requests
import json
import argparse
from dotenv import load_dotenv

load_dotenv()


def get_template_detail(template_id):
    """
    取得指定範本的詳細定義，包含簽署人角色與欄位配置。
    解析 search_key 以供自動化填充使用。

    注意：DottedSign API gateway 不支援 path-based template ID (如 /templates/35340)，
    必須使用 query parameter: GET /templates?template_id=35340
    """
    api_key = os.getenv("DOTTEDSIGN_API_KEY")
    url = "https://api.dottedsign.com/v1/templates"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json"
    }

    params = {"template_id": int(template_id)}

    print(f"📡 正在取得範本 #{template_id} 的詳細資訊...")
    response = requests.get(url, headers=headers, params=params)

    if response.status_code == 200:
        data = response.json().get("data", {})
        file_name = data.get("file_name", "Untitled")
        status = data.get("status", "N/A")
        details = data.get("details", [])

        print(f"✅ 範本名稱: {file_name}")
        print(f"   狀態: {status}")

        # 解析每個 Stage 的角色與欄位
        all_search_keys = []

        print(f"\n👥 簽署階段 ({len(details)} 個):")
        print("=" * 70)

        for i, stage in enumerate(details):
            role = stage.get("role", "N/A")
            stage_id = stage.get("stage_id")
            stage_type = stage.get("stage_type", "N/A")
            fields = stage.get("field_settings", [])

            print(f"\n  📋 Stage {i}: {role} (stage_id: {stage_id}, type: {stage_type})")
            print(f"     欄位數: {len(fields)}")
            print("-" * 60)

            for field in fields:
                fid = field.get("field_object_id", "N/A")
                ftype = field.get("field_type", "N/A")
                search_key = field.get("search_key")
                page = field.get("page", 0)
                options = field.get("options", {})
                force = options.get("force", False)

                if search_key:
                    print(f"     ★ search_key=\"{search_key}\" | type={ftype} | page={page} | force={force}")
                    all_search_keys.append({
                        "search_key": search_key,
                        "field_type": ftype,
                        "field_object_id": fid,
                        "stage_role": role,
                    })
                else:
                    fid_short = fid[:35] if len(fid) > 35 else fid
                    print(f"       (no key) | coord={field.get("coord", [])} | type={ftype} | page={page} | id={fid_short}")

        # 輸出可用於 field_settings 的模板
        if all_search_keys:
            print(f"\n{'=' * 70}")
            print(f"💡 可自動填充的欄位 ({len(all_search_keys)} 個):")
            print("-" * 50)
            template_settings = []
            for sk in all_search_keys:
                template_settings.append({
                    "search_key": sk["search_key"],
                    "options": {"default": f"<填入 {sk['search_key']} 的值>"}
                })
                print(f"  • {sk['search_key']} ({sk['field_type']}) — 由 {sk['stage_role']} 填寫")
            print(f"\n📋 field_settings JSON 模板:")
            print(json.dumps(template_settings, ensure_ascii=False, indent=2))
        else:
            print("\n⚠️ 此範本沒有設定 search_key 的欄位，無法透過 API 自動填充。")

        return data
    else:
        print(f"❌ 取得範本失敗 ({response.status_code}): {response.text}")
        return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="查看 DottedSign 範本的欄位定義")
    parser.add_argument("template_id", type=int, help="範本 ID")

    args = parser.parse_args()
    get_template_detail(args.template_id)
