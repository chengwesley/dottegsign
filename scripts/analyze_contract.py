#!/usr/bin/env python3
"""
DottedSign 合約文字提取與分析 (Contract Analyzer)
====================================================
下載已簽合約 PDF → 提取全文 → 輸出結構化摘要供 AI Agent 分析。

Usage:
  python3 analyze_contract.py <TASK_ID>
  python3 analyze_contract.py <TASK_ID> --output ./analysis/
  python3 analyze_contract.py <TASK_ID> --format json

Dependencies:
  pip install pdfplumber
"""

import os
import sys
import json
import argparse
import zipfile
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
from api_client import DottedSignClient, DottedSignAPIError

try:
    import pdfplumber
except ImportError:
    pdfplumber = None


def download_task_pdf(client, task_id, temp_dir):
    """下載任務 ZIP 並提取 PDF"""
    zip_path = os.path.join(temp_dir, f"task_{task_id}.zip")
    client.download(
        "/sign_tasks/download",
        params={"task_id": int(task_id), "file_types": "task"},
        output_path=zip_path,
    )

    # 解壓找 PDF
    pdf_paths = []
    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(temp_dir)
        for name in z.namelist():
            if name.lower().endswith(".pdf"):
                pdf_paths.append(os.path.join(temp_dir, name))

    return pdf_paths


def extract_text_from_pdf(pdf_path):
    """使用 pdfplumber 提取 PDF 全文"""
    if not pdfplumber:
        # Fallback: 基本提示
        return {
            "error": "pdfplumber 未安裝。請執行: pip install pdfplumber",
            "file": pdf_path,
        }

    pages = []
    full_text = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            pages.append({
                "page_number": i + 1,
                "text": text,
                "char_count": len(text),
            })
            full_text.append(text)

    return {
        "file": os.path.basename(pdf_path),
        "total_pages": len(pages),
        "total_chars": sum(p["char_count"] for p in pages),
        "pages": pages,
        "full_text": "\n\n".join(full_text),
    }


def get_task_metadata(client, task_id):
    """取得任務基本資訊"""
    try:
        data = client.get("/sign_tasks", params={"task_id": int(task_id)})
        task = data.get("data", {})
        return {
            "task_id": task.get("task_id"),
            "file_name": task.get("file_name"),
            "status": task.get("status"),
            "created_at": task.get("created_at"),
            "metadata": task.get("metadata", {}),
            "signers": [
                {"name": s.get("name"), "email": s.get("email"), "status": s.get("status")}
                for s in task.get("details", [])
            ],
        }
    except DottedSignAPIError:
        return {"task_id": task_id}


def main():
    parser = argparse.ArgumentParser(description="DottedSign 合約文字提取與分析")
    parser.add_argument("task_id", type=int, help="任務 ID")
    parser.add_argument("--output", "-o", default="./contract_analysis/", help="輸出目錄")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    client = DottedSignClient(dry_run=args.dry_run, json_output=(args.format == "json"))

    try:
        # Step 1: 取得任務資訊
        client.log(f"\n📋 正在分析任務 #{args.task_id}...")
        task_meta = get_task_metadata(client, args.task_id)
        client.log(f"   名稱: {task_meta.get('file_name', 'N/A')}")
        client.log(f"   狀態: {task_meta.get('status', 'N/A')}")

        # Step 2: 下載 PDF
        client.log(f"\n📥 下載合約 PDF...")
        with tempfile.TemporaryDirectory() as temp_dir:
            pdf_paths = download_task_pdf(client, args.task_id, temp_dir)

            if not pdf_paths:
                client.log("❌ 找不到 PDF 檔案")
                sys.exit(1)

            # Step 3: 提取文字
            client.log(f"\n📝 提取合約文字 ({len(pdf_paths)} 個 PDF)...")
            extractions = []
            for pdf_path in pdf_paths:
                client.log(f"   解析: {os.path.basename(pdf_path)}")
                extraction = extract_text_from_pdf(pdf_path)
                extractions.append(extraction)

            # Step 4: 組合結果
            result = {
                "task_id": args.task_id,
                "analyzed_at": datetime.now().isoformat(),
                "task_metadata": task_meta,
                "documents": extractions,
                "summary": {
                    "total_documents": len(extractions),
                    "total_pages": sum(e.get("total_pages", 0) for e in extractions),
                    "total_chars": sum(e.get("total_chars", 0) for e in extractions),
                },
                "ai_analysis_prompt": (
                    "請分析以上合約文字，提取以下資訊：\n"
                    "1. 合約雙方（甲方/乙方）\n"
                    "2. 合約期間（起迄日期）\n"
                    "3. 付款條件（金額、付款方式、期限）\n"
                    "4. 違約條款（罰則、賠償）\n"
                    "5. 競業/保密條款\n"
                    "6. 終止條件\n"
                    "7. 管轄法院\n"
                    "8. 風險評估（高/中/低）及理由"
                ),
            }

            # Step 5: 儲存
            os.makedirs(args.output, exist_ok=True)
            output_path = os.path.join(args.output, f"analysis_{args.task_id}.json")
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

        # 輸出
        if args.format == "json":
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            client.log(f"\n{'═' * 60}")
            client.log(f"✅ 合約分析完成！")
            client.log(f"   📄 文件數: {result['summary']['total_documents']}")
            client.log(f"   📃 總頁數: {result['summary']['total_pages']}")
            client.log(f"   📊 總字數: {result['summary']['total_chars']}")
            client.log(f"   💾 結果: {output_path}")
            client.log(f"{'═' * 60}")
            client.log(f"\n💡 AI Agent 可讀取 {output_path} 進行深度分析")

    except DottedSignAPIError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
