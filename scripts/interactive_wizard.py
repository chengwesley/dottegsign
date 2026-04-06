#!/usr/bin/env python3
"""
DottedSign 互動式簽署嚮導 (Interactive Signing Wizard)
========================================================
支援兩種模式：

  模式 A — 範本模式（Template Mode）
    - 列出帳戶中的簽署範本 → 使用者挑選 → 查詢欄位 → 填入值 → 發送
    - 適合：公司有標準化的簽署文件範本

  模式 B — PDF 直發模式（PDF File Mode）
    - 直接上傳本地 PDF → 指定簽署人 → 發送
    - 適合：AI 已生成好合約 PDF，要立即寄出簽署

使用方式：
  互動模式（由嚮導引導）：
    python3 .agent/skills/dottedsign_automation/scripts/interactive_wizard.py

  PDF 直發模式（AI Agent 直接呼叫）：
    python3 .agent/skills/dottedsign_automation/scripts/interactive_wizard.py \\
      --file /path/to/contract.pdf \\
      --email signer@example.com \\
      --name "王小明" \\
      [--task_name "合約名稱"] [--message "訊息"] [--days 7] \\
      [--sig_x 150] [--sig_y 300] [--sig_page 0]
"""

import os
import sys
import json
import time
import argparse
import requests
from dotenv import load_dotenv

load_dotenv()

# ───────────────────────────────────── helpers ───────────────────────────────
def get_api_key():
    key = os.getenv("DOTTEDSIGN_API_KEY")
    if not key:
        print("❌ 找不到 DOTTEDSIGN_API_KEY，請確認 .env 檔案設定。")
        sys.exit(1)
    return key


def hr(char="─", width=65):
    print(char * width)


def prompt(label, default=None, required=True):
    """顯示提示並讀取輸入，支援預設值。"""
    hint = f" [{default}]" if default is not None else ""
    while True:
        val = input(f"  → {label}{hint}: ").strip()
        if not val and default is not None:
            return default
        if val:
            return val
        if not required:
            return ""
        print("    ⚠️  此欄位為必填，請重新輸入。")


def confirm(question, default="y"):
    hint = "(Y/n)" if default == "y" else "(y/N)"
    ans = input(f"  → {question} {hint}: ").strip().lower()
    if not ans:
        return default == "y"
    return ans in ("y", "yes", "是", "1")


def print_result(resp):
    """統一輸出發送結果。"""
    print()
    hr("═")
    if resp.status_code in (200, 201):
        task_id = resp.json().get("data", {}).get("task_id", "N/A")
        print(f"  ✅ 任務送出成功！")
        print(f"  🎉 Task ID: {task_id}")
        print(f"  👉 追蹤狀態指令：")
        print(f"     python3 .agent/skills/dottedsign_automation/scripts/list_tasks.py --task_id {task_id}")
    else:
        print(f"  ❌ 送出失敗 ({resp.status_code})")
        try:
            print(json.dumps(resp.json(), ensure_ascii=False, indent=2))
        except Exception:
            print(resp.text)
    hr("═")


# ══════════════════════════════════════════════════════════════════════════════
#  模式 B — PDF 直發模式
# ══════════════════════════════════════════════════════════════════════════════

def pdf_upload_and_send(api_key, file_path, email, name,
                        task_name=None, message=None, due_days=None,
                        sig_x=150.0, sig_y=300.0, sig_page=0):
    """
    PDF 直發三步驟：
      1. 建立 file_mission（取得上傳 URL）
      2. PUT 上傳二進制檔案
      3. 建立 sign_task
    """
    headers_json = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    file_name = os.path.basename(file_path)
    auto_task_name = task_name or f"【PDF簽署】{file_name}"

    # ── Step B-1: 建立 File Mission ──────────────────────────────────────────
    print(f"\n  📡 [1/3] 初始化上傳任務室: {file_name} ...")
    r1 = requests.post(
        "https://api.dottedsign.com/v1/file_missions",
        headers=headers_json,
        json={"file_objects": [{"file_name": file_name}]},
    )
    if r1.status_code not in (200, 201):
        print(f"  ❌ 初始化失敗 ({r1.status_code}): {r1.text}")
        return None

    mission_data = r1.json()["data"]
    mid          = mission_data["file_mission_id"]
    upload_url   = mission_data["files"][0]["upload_link"]

    # ── Step B-2: 上傳 PDF 二進制 ────────────────────────────────────────────
    print(f"  📤 [2/3] 上傳 PDF 至雲端 ...")
    with open(file_path, "rb") as f:
        r2 = requests.put(upload_url, data=f, headers={"Content-Type": "application/pdf"})
    if r2.status_code != 200:
        print(f"  ❌ 上傳失敗 ({r2.status_code}): {r2.text}")
        return None

    print("  ⏳ 等待雲端處理 (5 秒) ...")
    time.sleep(5)

    # ── Step B-3: 建立 Sign Task ─────────────────────────────────────────────
    print(f"  📝 [3/3] 建立簽署任務，寄送給 {name} <{email}> ...")

    task_setting = {
        "owner_informable": True  # 💡 NEW FIX: Default to True to allow reminders
    }
    if message:
        task_setting["message"] = message
    if due_days:
        task_setting["due_date"] = int(time.time()) + int(due_days) * 86400

    payload = {
        "file_name":        auto_task_name,
        "file_mission_id":  int(mid),
        "start":            True,
        "has_order":        True,  # 💡 NEW FIX: Ensures 400001 resolution
        "task_setting":     task_setting,
        "stages": [
            {
                "email":        email,
                "name":         name,
                "role":         "signer",
                "stage_type":   "sign",
                "signer_type":  "normal_signer",
                "field_settings": [
                    {
                        "field_type": "signature",
                        "page":       int(sig_page),
                        "search_key": "signature_1", # 💡 NEW FIX
                        "coord":      [float(sig_x), float(sig_y), 
                                       float(sig_x) + 120.0, float(sig_y) + 60.0],
                        "options":    {"force": True} # 💡 NEW FIX
                    }
                ],
                "stage_setting": { # 💡 NEW FIX: Defend against App Token defaults
                    "forward_enable": True,
                    "decline_enable": True,
                    "informable":     True  # 💡 NEW FIX: Default to True to allow reminders
                }
            }
        ],
    }

    print("\n  📋 實際送出的 Payload（供除錯用）：")
    print(json.dumps(payload, ensure_ascii=False, indent=2))

    r3 = requests.post(
        "https://api.dottedsign.com/v1/sign_tasks",
        headers=headers_json,
        json=payload,
    )
    return r3


def run_pdf_interactive(api_key):
    """PDF 直發模式 — 互動式收集必要資訊。"""
    print("\n╔══════════════════════════════════════════════════════════════╗")
    print("║            PDF 直發模式 ▸ 上傳合約並發送簽署                  ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print("  請填入 PDF 路徑與收件人資訊：\n")

    # 收集 PDF 路徑
    while True:
        file_path = prompt("PDF 檔案路徑（絕對路徑或相對路徑）")
        if os.path.isfile(file_path):
            break
        print(f"  ⚠️  找不到檔案：{file_path}，請重新輸入。")

    email = prompt("簽署人信箱 (email)")
    name  = prompt("簽署人姓名 (name)")

    print("\n  ── 簽名格位置設定（PDF 座標）──")
    print("  （留空使用預設值：X=150, Y=300, 第1頁）")
    sig_x    = prompt("簽名格 X 座標", default="150", required=False)
    sig_y    = prompt("簽名格 Y 座標", default="300", required=False)
    sig_page = prompt("所在頁碼 (0=第1頁)", default="0", required=False)

    print("\n  ── 選填設定（Enter 略過）──")
    task_name = prompt("任務名稱（留空自動產生）", required=False)
    message   = prompt("任務訊息", required=False)
    due_days  = prompt("截止天數（幾天後到期）", required=False)

    # 預覽確認
    print("\n╔══════════════════════════════════════════════════════════════╗")
    print("║            預覽 & 確認送出                                    ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print(f"  PDF 檔案：{file_path}")
    print(f"  任務名稱：{task_name or '（自動產生）'}")
    print(f"  簽署人：{name} <{email}>")
    print(f"  簽名格：第 {int(sig_page)+1} 頁，座標 ({sig_x}, {sig_y})")
    if message:
        print(f"  訊息：{message}")
    if due_days:
        print(f"  截止：{due_days} 天後")
    print()

    if not confirm("確認送出任務？", default="y"):
        print("\n  🚫 已取消。")
        sys.exit(0)

    resp = pdf_upload_and_send(
        api_key, file_path, email, name,
        task_name=task_name or None,
        message=message or None,
        due_days=int(due_days) if due_days and due_days.isdigit() else None,
        sig_x=float(sig_x), sig_y=float(sig_y), sig_page=int(sig_page),
    )
    if resp is not None:
        print_result(resp)


def run_pdf_direct(api_key, args):
    """PDF 直發模式 — AI Agent 帶參數直接呼叫（非互動）。"""
    print("\n╔══════════════════════════════════════════════════════════════╗")
    print("║   🖊️  DottedSign PDF 直發模式（AI Agent）                     ║")
    print("╚══════════════════════════════════════════════════════════════╝")

    if not os.path.isfile(args.file):
        print(f"  ❌ 找不到 PDF 檔案：{args.file}")
        sys.exit(1)

    print(f"  📄 PDF：{args.file}")
    print(f"  👤 收件人：{args.name} <{args.email}>")

    resp = pdf_upload_and_send(
        api_key, args.file, args.email, args.name,
        task_name=args.task_name,
        message=args.message,
        due_days=args.days,
        sig_x=args.sig_x, sig_y=args.sig_y, sig_page=args.sig_page,
    )
    if resp is not None:
        print_result(resp)


# ══════════════════════════════════════════════════════════════════════════════
#  模式 A — 範本模式
# ══════════════════════════════════════════════════════════════════════════════

def fetch_templates(api_key, per_page=20, page=1):
    url = "https://api.dottedsign.com/v1/templates/list"
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    params  = {"per_page": per_page, "page": page}
    resp = requests.get(url, headers=headers, params=params)
    if resp.status_code != 200:
        print(f"❌ 取得範本列表失敗 ({resp.status_code}): {resp.text}")
        return [], 0
    data = resp.json().get("data", {})
    return data.get("templates", []), data.get("total_count", 0)


def step1_select_template(api_key):
    print("\n╔══════════════════════════════════════════════════════════════╗")
    print("║            Step 1 ▸ 選擇簽署範本                              ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print("📡 正在從 DottedSign 拉取範本列表...\n")

    templates, total = fetch_templates(api_key)
    if not templates:
        print("📭 帳戶中沒有任何範本，請先至 DottedSign 建立範本。")
        sys.exit(0)

    hr()
    print(f"  找到 {total} 個範本：\n")
    for idx, t in enumerate(templates, 1):
        tid  = t.get("template_id", "N/A")
        name = t.get("file_name", "Untitled")
        print(f"  [{idx:>2}] ID: {tid}  |  {name}")
    hr()

    while True:
        choice = input("\n  → 請輸入範本編號 (1~{}) 或直接輸入範本 ID: ".format(len(templates))).strip()
        if choice.isdigit():
            idx = int(choice)
            if 1 <= idx <= len(templates):
                return templates[idx - 1]
            matching = [t for t in templates if str(t.get("template_id")) == choice]
            if matching:
                return matching[0]
        print("  ⚠️  無效的選擇，請重新輸入。")


def fetch_template_detail(api_key, template_id):
    url     = "https://api.dottedsign.com/v1/templates"
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    params  = {"template_id": int(template_id)}
    resp = requests.get(url, headers=headers, params=params)
    if resp.status_code != 200:
        print(f"❌ 取得範本詳情失敗 ({resp.status_code}): {resp.text}")
        return None
    return resp.json().get("data", {})


def extract_fillable_fields(detail):
    stages   = detail.get("details", [])
    fillable = []
    stage_info = []
    for i, stage in enumerate(stages):
        role       = stage.get("role", f"Stage {i}")
        stage_id   = stage.get("stage_id")
        stage_type = stage.get("stage_type", "sign")
        fields     = stage.get("field_settings", [])
        s = {"stage_idx": i, "role": role, "stage_id": stage_id,
             "stage_type": stage_type, "fillable_fields": []}
        for f in fields:
            sk = f.get("search_key")
            if sk:
                entry = {"search_key": sk, "field_type": f.get("field_type", "text"),
                         "stage_idx": i, "stage_role": role}
                fillable.append(entry)
                s["fillable_fields"].append(entry)
        stage_info.append(s)
    return stage_info, fillable


def step2_inspect_fields(api_key, template):
    tid  = template.get("template_id")
    name = template.get("file_name", "Untitled")
    print(f"\n╔══════════════════════════════════════════════════════════════╗")
    print(f"║            Step 2 ▸ 查詢範本欄位                              ║")
    print(f"╚══════════════════════════════════════════════════════════════╝")
    print(f"📡 正在取得範本 [{tid}] {name} 的欄位資訊...\n")

    detail = fetch_template_detail(api_key, tid)
    if not detail:
        sys.exit(1)
    stage_info, fillable = extract_fillable_fields(detail)

    hr()
    print(f"  範本名稱: {name}  ｜  簽署階段: {len(stage_info)} 個")
    hr()
    for s in stage_info:
        print(f"\n  📋 Stage {s['stage_idx']}: {s['role']}")
        if s["fillable_fields"]:
            for f in s["fillable_fields"]:
                print(f"     ★ {f['search_key']} ({f['field_type']})")
        else:
            print("     （此階段無可自動填充的欄位）")

    if not fillable:
        print("\n  ⚠️  此範本沒有設定 search_key 的欄位，無法透過 API 自動填充。")
        if not confirm("仍要繼續發送（不帶欄位預填）？", default="n"):
            sys.exit(0)

    return stage_info, fillable, detail


def step3_collect_field_values(fillable):
    if not fillable:
        return {}
    print(f"\n╔══════════════════════════════════════════════════════════════╗")
    print(f"║            Step 3 ▸ 填入欄位資料                              ║")
    print(f"╚══════════════════════════════════════════════════════════════╝")
    print("  請依序為每個欄位輸入預設值（Enter 留空跳過）：\n")
    values = {}
    seen   = set()
    for f in fillable:
        sk = f["search_key"]
        if sk in seen:
            continue
        seen.add(sk)
        role_hint  = f"由「{f['stage_role']}」填寫" if f["stage_role"] else ""
        ftype_hint = f"，類型：{f['field_type']}" if f["field_type"] != "text" else ""
        val = prompt(f"欄位 '{sk}' {role_hint}{ftype_hint}", required=False)
        if val:
            values[sk] = val
    return values


def step4_collect_signers(stage_info):
    print(f"\n╔══════════════════════════════════════════════════════════════╗")
    print(f"║            Step 4 ▸ 設定收件人資訊                            ║")
    print(f"╚══════════════════════════════════════════════════════════════╝")
    print("  請為每個簽署階段填入收件人信箱與名稱：\n")
    stages_payload = []
    for s in stage_info:
        print(f"  📋 Stage {s['stage_idx']}: {s['role']}")
        email = prompt("信箱 (email)")
        name  = prompt("姓名 (name)", default=s["role"])
        stages_payload.append({
            "stage_idx":  s["stage_idx"],
            "stage_id":   s["stage_id"],
            "stage_type": s["stage_type"],
            "email":      email,
            "name":       name,
        })
        print()
    return stages_payload


def step5_optional_settings():
    print(f"\n╔══════════════════════════════════════════════════════════════╗")
    print(f"║            Step 5 ▸ 選填設定（可直接 Enter 略過）             ║")
    print(f"╚══════════════════════════════════════════════════════════════╝")
    task_name = prompt("任務名稱（留空自動產生）", required=False)
    message   = prompt("任務訊息", required=False)
    due_days  = prompt("截止天數（幾天後到期）", required=False)
    cc_email  = prompt("副本信箱 (cc_email)", required=False)
    cc_name   = prompt("副本名稱 (cc_name)", required=False) if cc_email else ""
    return {
        "task_name": task_name,
        "message":   message,
        "due_days":  int(due_days) if due_days and due_days.isdigit() else None,
        "cc_email":  cc_email,
        "cc_name":   cc_name,
    }


def step6_preview_and_confirm_template(template, stages_payload, field_values, opts):
    print(f"\n╔══════════════════════════════════════════════════════════════╗")
    print(f"║            Step 6 ▸ 預覽 & 確認送出                           ║")
    print(f"╚══════════════════════════════════════════════════════════════╝")
    print(f"  範本：{template.get('file_name')} (ID: {template.get('template_id')})")
    if opts["task_name"]:
        print(f"  任務名稱：{opts['task_name']}")
    if opts["message"]:
        print(f"  訊息：{opts['message']}")
    if opts["due_days"]:
        print(f"  截止：{opts['due_days']} 天後")
    if opts["cc_email"]:
        print(f"  副本：{opts['cc_email']} ({opts['cc_name']})")
    print("\n  簽署人：")
    for s in stages_payload:
        print(f"    Stage {s['stage_idx']} ({s['stage_type']}): {s['name']} <{s['email']}>")
    if field_values:
        print("\n  預填欄位：")
        for k, v in field_values.items():
            print(f"    {k}: {v}")
    print()
    return confirm("確認送出任務？", default="y")


def step7_send_template(api_key, template, stages_payload, field_values, opts):
    now = int(time.time())
    auto_name = opts["task_name"] or f"【{template.get('file_name', 'Task')}】{stages_payload[0]['name']}"

    task_setting = {
        "owner_informable": True  # 💡 NEW FIX: Default to True
    }
    if opts["message"]:
        task_setting["message"] = opts["message"]
    if opts["due_days"]:
        task_setting["due_date"] = now + opts["due_days"] * 86400
    if opts["cc_email"]:
        task_setting["cc_infos"] = [{"email": opts["cc_email"],
                                      "name": opts["cc_name"] or "CC"}]

    all_field_settings = [
        {"search_key": k, "options": {"default": v}}
        for k, v in field_values.items()
    ]
    stages = [{"email": s["email"], "name": s["name"],
               "field_settings": all_field_settings,
               "stage_setting": {"informable": True}} for s in stages_payload]

    payload = {
        "template_id":  int(template.get("template_id")),
        "file_name":    auto_name,
        "start":        True,
        "task_setting": task_setting,
        "stages":       stages,
    }

    print("\n  📋 實際送出的 Payload（供除錯用）：")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print("\n📡 正在送出任務...")

    resp = requests.post(
        "https://api.dottedsign.com/v1/sign_tasks/quick_create",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type":  "application/json",
            "Accept":        "application/json",
        },
        data=json.dumps(payload),
    )
    print_result(resp)
    return resp


def run_template_interactive(api_key):
    """範本模式 — 全互動式引導。"""
    template                           = step1_select_template(api_key)
    stage_info, fillable, detail       = step2_inspect_fields(api_key, template)
    field_values                       = step3_collect_field_values(fillable)
    stages_payload                     = step4_collect_signers(stage_info)
    opts                               = step5_optional_settings()
    if not step6_preview_and_confirm_template(template, stages_payload, field_values, opts):
        print("\n  🚫 已取消，任務未送出。")
        sys.exit(0)
    step7_send_template(api_key, template, stages_payload, field_values, opts)


# ══════════════════════════════════════════════════════════════════════════════
#  主入口
# ══════════════════════════════════════════════════════════════════════════════

def parse_args():
    p = argparse.ArgumentParser(
        description="DottedSign 互動式簽署嚮導 — 支援範本模式與 PDF 直發模式",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    # PDF 直發模式參數（帶 --file 時直接進入非互動模式）
    p.add_argument("--file",      help="PDF 檔案路徑（帶此參數啟用 PDF 直發模式）")
    p.add_argument("--email",     help="簽署人信箱")
    p.add_argument("--name",      help="簽署人姓名")
    p.add_argument("--task_name", help="任務名稱（選填）")
    p.add_argument("--message",   help="發送訊息（選填）")
    p.add_argument("--days",      type=int, help="截止天數（選填）")
    p.add_argument("--sig_x",     type=float, default=150.0, help="簽名格 X 座標 (default: 150)")
    p.add_argument("--sig_y",     type=float, default=300.0, help="簽名格 Y 座標 (default: 300)")
    p.add_argument("--sig_page",  type=int,   default=0,     help="簽名格所在頁碼 (default: 0)")
    return p.parse_args()


def main():
    args    = parse_args()
    api_key = get_api_key()

    # ── 非互動模式：--file + --email + --name 全部帶齊，AI 直接呼叫 ────────
    if args.file and args.email and args.name:
        run_pdf_direct(api_key, args)
        return

    # ── 互動模式：讓使用者選擇 ───────────────────────────────────────────────
    print("\n╔══════════════════════════════════════════════════════════════╗")
    print("║   🖊️  DottedSign 互動式簽署嚮導 (Interactive Wizard)          ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print()
    print("  請選擇簽署模式：")
    print("  [1] 範本模式 — 從帳戶中選取已建立的簽署範本")
    print("  [2] PDF 直發 — 上傳本地 PDF 合約並直接發送簽署")
    print()

    while True:
        mode = input("  → 請輸入模式 (1 或 2): ").strip()
        if mode == "1":
            run_template_interactive(api_key)
            break
        elif mode == "2":
            run_pdf_interactive(api_key)
            break
        else:
            print("  ⚠️  請輸入 1 或 2。")


if __name__ == "__main__":
    main()
