import os
import requests
from dotenv import load_dotenv

# 加載環境變數
load_dotenv()

def get_new_token():
    """
    使用 Client Credentials 向點點簽 API 獲取新的 Access Token 
    """
    token_url = "https://api.dottedsign.com/v1/oauth/token"
    # 從環境變數讀取（請在 .env 設定 CLIENT_ID 與 CLIENT_SECRET）
    client_id = os.getenv("CLIENT_ID") or os.getenv("DOTTEDSIGN_CLIENT_ID")
    client_secret = os.getenv("CLIENT_SECRET") or os.getenv("DOTTEDSIGN_CLIENT_SECRET")
    if not client_id or not client_secret:
        print("❌ 找不到 CLIENT_ID / CLIENT_SECRET，請確認 .env 設定。")
        return None

    payload = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret
    }

    try:
        print(f"正在向 {token_url} 請求 Token...")
        # 改用 OAuth2 標準的 Form-encoded 格式
        response = requests.post(token_url, data=payload)
        data = response.json()

        if response.status_code == 200:
            access_token = data.get("access_token")
            # 更新 .env 檔案中的 Token (保持定值在工作目錄)
            update_env_file(access_token)
            print(f"✅ 成功取得 Token: {access_token[:10]}...")
            return access_token
        else:
            print(f"❌ 獲取失敗: {response.text}")
            return None
    except Exception as e:
        print(f"⚠️ 發生錯誤: {str(e)}")
        return None

def update_env_file(token):
    # 搜尋專案根目錄的 .env 進行同步更新
    env_path = ".env"
    if not os.path.exists(env_path):
        env_path = os.path.join(os.path.dirname(__file__), "../../../.env")

    with open(env_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    with open(env_path, "w", encoding="utf-8") as f:
        for line in lines:
            if line.startswith("DOTTEDSIGN_API_KEY="):
                f.write(f"DOTTEDSIGN_API_KEY={token}\n")
            else:
                f.write(line)
    print("✅ 已同步更新 .env 檔案。")

if __name__ == "__main__":
    get_new_token()
