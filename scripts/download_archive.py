import os
import requests
import argparse
from dotenv import load_dotenv

load_dotenv()


def download_completed_pdf(task_id, output_dir="./downloads"):
    """
    下載已完成簽署的 ZIP（含 PDF）。
    API: GET /v1/sign_tasks/download  scope: sign_tasks.download.read
    """
    api_key = os.getenv("DOTTEDSIGN_API_KEY")
    url = "https://api.dottedsign.com/v1/sign_tasks/download"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/zip"
    }

    params = {"task_id": int(task_id), "file_types": "task,audit_trail"}

    print(f"📥 正在下載任務 #{task_id} 的簽署檔案（ZIP）...")
    response = requests.get(url, headers=headers, params=params, stream=True)

    if response.status_code != 200:
        print(f"❌ 下載失敗 ({response.status_code}): {response.text}")
        return None

    # 建立下載目錄
    os.makedirs(output_dir, exist_ok=True)
    filename = f"task_{task_id}_signed.zip"
    filepath = os.path.join(output_dir, filename)

    with open(filepath, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    size_kb = os.path.getsize(filepath) / 1024
    print(f"✅ 下載完成！({size_kb:.1f} KB) → {filepath}")
    return filepath


def archive_task(task_id):
    """
    將任務歸檔到封存區。
    """
    api_key = os.getenv("DOTTEDSIGN_API_KEY")
    url = "https://api.dottedsign.com/v1/sign_tasks/archive"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    payload = {"task_id": int(task_id)}

    print(f"🗄️ 正在歸檔任務 #{task_id}...")
    response = requests.post(url, headers=headers, json=payload)

    if response.status_code in [200, 201]:
        print(f"✅ 任務 #{task_id} 已成功歸檔！")
        return True
    else:
        print(f"❌ 歸檔失敗 ({response.status_code}): {response.text}")
        return False


def download_and_archive(task_id, output_dir="./downloads", skip_archive=False):
    """
    完整流程：下載 PDF → 歸檔任務。
    """
    print(f"🚀 開始處理任務 #{task_id} 的下載與歸檔流程...")
    print("=" * 60)

    # Step 1: 下載
    filepath = download_completed_pdf(task_id, output_dir)

    if filepath and not skip_archive:
        # Step 2: 歸檔
        print()
        archive_task(task_id)

    print("=" * 60)
    if filepath:
        print(f"🎉 全部完成！PDF 已存檔至: {filepath}")
    else:
        print("⚠️ 流程未完全成功，請確認任務狀態。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="下載已完成的簽署 PDF 並歸檔任務")
    parser.add_argument("task_id", type=int, help="任務 ID")
    parser.add_argument("--output_dir", default="./downloads", help="PDF 儲存目錄 (預設: ./downloads)")
    parser.add_argument("--skip_archive", action="store_true", help="僅下載，不歸檔")

    args = parser.parse_args()
    download_and_archive(args.task_id, args.output_dir, args.skip_archive)
