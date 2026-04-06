#!/usr/bin/env python3
"""
DottedSign Authorization Code Flow — 取得使用者身分的 Token

使用方式:
    python3 get_user_token.py

流程:
    1. 在本地啟動 HTTP server (port 8900) 接收 callback
    2. 自動開啟瀏覽器到 DottedSign 授權頁面
    3. 使用者登入並授權
    4. 收到 authorization code 後自動換取 access token
    5. 將 token 存入 .env (DOTTEDSIGN_USER_TOKEN)

為什麼需要這個？
    Client Credentials 取得的 token 代表「API 應用」身分，
    某些操作（如催簽 resend）要求「使用者」身分的 token。
"""

import os
import sys
import json
import webbrowser
import requests
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from dotenv import load_dotenv

load_dotenv()

# 設定
AUTHORIZE_URL = "https://api.dottedsign.com/v1/oauth/authorize"
TOKEN_URL = "https://api.dottedsign.com/v1/oauth/token"
REDIRECT_URI = "http://localhost:8900/callback"
PORT = 8900

# 用來在 handler 和主線程之間傳遞 code
auth_result = {"code": None, "error": None}


class CallbackHandler(BaseHTTPRequestHandler):
    """處理 DottedSign OAuth callback 的 HTTP handler"""

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if parsed.path == "/callback":
            if "code" in params:
                auth_result["code"] = params["code"][0]
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(
                    "<!DOCTYPE html><html><body style='font-family:system-ui;text-align:center;padding:60px'>"
                    "<h1>✅ 授權成功！</h1>"
                    "<p>已取得授權碼，可以關閉此頁面。</p>"
                    "<script>setTimeout(()=>window.close(),2000)</script>"
                    "</body></html>".encode("utf-8")
                )
            elif "error" in params:
                auth_result["error"] = params.get("error_description", params["error"])[0]
                self.send_response(400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(
                    f"<!DOCTYPE html><html><body style='font-family:system-ui;text-align:center;padding:60px'>"
                    f"<h1>❌ 授權失敗</h1>"
                    f"<p>{auth_result['error']}</p>"
                    f"</body></html>".encode("utf-8")
                )
            else:
                self.send_response(400)
                self.end_headers()
        elif parsed.path == "/":
            # 處理 DottedSign 的 Webhook/Redirect URI 驗證測試
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write("OK".encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

        # 收到 callback 後關閉 server
        threading.Thread(target=self.server.shutdown).start()

    def log_message(self, format, *args):
        """靜音日誌"""
        pass


def update_env_file(key, value):
    """更新或新增 .env 檔案中的指定 key"""
    env_path = ".env"
    if not os.path.exists(env_path):
        env_path = os.path.join(os.path.dirname(__file__), "../../../.env")

    lines = []
    found = False

    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

    with open(env_path, "w", encoding="utf-8") as f:
        for line in lines:
            if line.startswith(f"{key}="):
                f.write(f"{key}={value}\n")
                found = True
            else:
                f.write(line)
        if not found:
            f.write(f"{key}={value}\n")


def main():
    client_id = os.getenv("CLIENT_ID") or os.getenv("DOTTEDSIGN_CLIENT_ID")
    client_secret = os.getenv("CLIENT_SECRET") or os.getenv("DOTTEDSIGN_CLIENT_SECRET")

    if not client_id or not client_secret:
        print("❌ 缺少 CLIENT_ID 或 CLIENT_SECRET 環境變數")
        sys.exit(1)

    # Step 1: 啟動本地 HTTP server
    server = HTTPServer(("localhost", PORT), CallbackHandler)
    server_thread = threading.Thread(target=server.serve_forever)
    server_thread.daemon = True
    server_thread.start()
    print(f"🖥️  本地 callback server 已啟動 (port {PORT})")

    # Step 2: 開啟瀏覽器到授權頁面
    scopes = "sign_tasks.management.read sign_tasks.management.write sign_tasks.general.read sign_tasks.general.write"
    auth_url = (
        f"{AUTHORIZE_URL}"
        f"?client_id={client_id}"
        f"&response_type=code"
        f"&redirect_uri={REDIRECT_URI}"
        f"&scope={scopes}"
    )
    print(f"🌐 正在開啟瀏覽器...")
    print(f"   授權頁面: {auth_url}")
    print()
    print("👉 請在瀏覽器中登入 DottedSign 並授權，完成後會自動返回。")
    print("   (如果瀏覽器沒有自動開啟，請手動貼上上面的 URL)")
    print()
    webbrowser.open(auth_url)

    # Step 3: 等待 callback
    server_thread.join(timeout=120)  # 最多等 2 分鐘

    if auth_result["error"]:
        print(f"❌ 授權失敗: {auth_result['error']}")
        sys.exit(1)

    if not auth_result["code"]:
        print("❌ 等待逾時，未收到授權碼。")
        sys.exit(1)

    code = auth_result["code"]
    print(f"✅ 收到授權碼: {code[:10]}...")

    # Step 4: 用 authorization code 換取 access token
    print("🔄 正在用授權碼換取 User Token...")
    token_payload = {
        "grant_type": "authorization_code",
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "redirect_uri": REDIRECT_URI,
    }

    resp = requests.post(TOKEN_URL, json=token_payload)

    if resp.status_code == 200:
        data = resp.json()
        access_token = data.get("access_token")
        scope = data.get("scope", "N/A")
        expires_in = data.get("expires_in", "N/A")

        # 存入 .env
        update_env_file("DOTTEDSIGN_USER_TOKEN", access_token)

        print()
        print("🎉 成功取得 User Token！")
        print(f"   Token: {access_token[:15]}...")
        print(f"   Scope: {scope}")
        print(f"   有效期: {expires_in}s ({expires_in // 3600}h)")
        print(f"   ✅ 已存入 .env (DOTTEDSIGN_USER_TOKEN)")
        print()
        print("💡 使用方式: 催簽時加上 --user 參數即可使用 User Token")
        return access_token
    else:
        print(f"❌ 換取 Token 失敗 ({resp.status_code}): {resp.text}")
        sys.exit(1)


if __name__ == "__main__":
    main()
