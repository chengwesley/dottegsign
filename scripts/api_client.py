#!/usr/bin/env python3
"""
DottedSign 統一 API 客戶端 (Unified API Client)
=================================================
所有腳本共用的 API 存取層，提供：
  - Token 自動選擇（USER_TOKEN > API_KEY）
  - 401 自動刷新 Token 並重試
  - 429/5xx 指數退避重試（最多 3 次）
  - 統一錯誤處理
  - dry-run 模式（印 payload 不發送）
  - JSON 結構化輸出
"""

import os
import sys
import json
import time
import requests
from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://api.dottedsign.com/v1"


class DottedSignAPIError(Exception):
    """統一的 API 錯誤類別"""
    def __init__(self, status_code, error_code=None, error_message=None, error_key=None):
        self.status_code = status_code
        self.error_code = error_code
        self.error_message = error_message
        self.error_key = error_key
        super().__init__(f"[{status_code}] {error_key}: {error_message}")


class DottedSignClient:
    """
    統一的 DottedSign API 客戶端。

    Usage:
        client = DottedSignClient()
        tasks = client.get("/sign_tasks/list", params={"per_page": 10})

        client = DottedSignClient(dry_run=True)
        client.post("/sign_tasks", payload={...})  # 只印 payload，不發送
    """

    def __init__(self, dry_run=False, json_output=False, max_retries=3):
        self.dry_run = dry_run
        self.json_output = json_output
        self.max_retries = max_retries
        self._token = None
        self._resolve_token()

    def _resolve_token(self):
        """優先使用 API_KEY（可自動刷新），USER_TOKEN 為備選（User-level 操作用）"""
        self._token = (
            os.getenv("DOTTEDSIGN_API_KEY")
            or os.getenv("DOTTEDSIGN_USER_TOKEN")
        )
        if not self._token:
            raise DottedSignAPIError(0, error_message="找不到 DOTTEDSIGN_USER_TOKEN 或 DOTTEDSIGN_API_KEY，請確認 .env")

    def _headers(self, content_type="application/json", accept="application/json"):
        h = {"Authorization": f"Bearer {self._token}", "Accept": accept}
        if content_type:
            h["Content-Type"] = content_type
        return h

    def _refresh_token(self):
        """嘗試用 Client Credentials 刷新 Token"""
        client_id = os.getenv("CLIENT_ID")
        client_secret = os.getenv("CLIENT_SECRET")
        if not client_id or not client_secret:
            return False

        try:
            resp = requests.post(
                f"{BASE_URL}/oauth/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": client_id,
                    "client_secret": client_secret,
                },
            )
            if resp.status_code == 200:
                new_token = resp.json().get("access_token")
                if new_token:
                    self._token = new_token
                    # 同步寫回 .env
                    self._update_env(new_token)
                    self.log("🔑 Token 已自動刷新")
                    return True
        except Exception:
            pass
        return False

    def _update_env(self, token):
        """更新 .env 中的 DOTTEDSIGN_API_KEY"""
        env_path = ".env"
        if not os.path.exists(env_path):
            env_path = os.path.join(os.path.dirname(__file__), "../../../../.env")
        if not os.path.exists(env_path):
            return
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            with open(env_path, "w", encoding="utf-8") as f:
                for line in lines:
                    if line.startswith("DOTTEDSIGN_API_KEY="):
                        f.write(f"DOTTEDSIGN_API_KEY={token}\n")
                    else:
                        f.write(line)
        except Exception:
            pass

    def log(self, message):
        """輸出日誌（json_output 模式下靜默）"""
        if not self.json_output:
            print(message)

    def _request(self, method, path, params=None, payload=None,
                 accept="application/json", stream=False):
        """核心請求方法，含重試與 Token 刷新邏輯"""
        url = f"{BASE_URL}{path}" if path.startswith("/") else f"{BASE_URL}/{path}"

        if self.dry_run and method in ("POST", "PUT", "PATCH", "DELETE"):
            self.log(f"\n🏜️  [DRY-RUN] {method} {url}")
            if payload:
                self.log(json.dumps(payload, ensure_ascii=False, indent=2))
            return {"dry_run": True, "method": method, "url": url, "payload": payload}

        last_error = None
        for attempt in range(self.max_retries + 1):
            try:
                headers = self._headers(
                    content_type="application/json" if method != "GET" else None,
                    accept=accept,
                )

                resp = requests.request(
                    method, url,
                    headers=headers,
                    params=params,
                    json=payload if method != "GET" else None,
                    stream=stream,
                    timeout=60,
                )

                # 401: 嘗試刷新 Token 後重試
                if resp.status_code == 401 and attempt == 0:
                    self.log("⚠️  Token 過期，嘗試自動刷新...")
                    if self._refresh_token():
                        continue
                    raise DottedSignAPIError(401, error_message="Token 無效且無法自動刷新，請執行 get_token.py")

                # 429 / 5xx: 指數退避重試
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    wait = 2 ** attempt
                    self.log(f"⏳ 伺服器回應 {resp.status_code}，{wait} 秒後重試 ({attempt+1}/{self.max_retries})...")
                    time.sleep(wait)
                    continue

                # 成功（含 stream 下載）
                if stream:
                    return resp

                if resp.status_code in (200, 201):
                    return resp.json()

                # 其他錯誤
                try:
                    err = resp.json()
                    raise DottedSignAPIError(
                        resp.status_code,
                        error_code=err.get("error_code"),
                        error_message=err.get("error_message"),
                        error_key=err.get("error_key"),
                    )
                except (ValueError, KeyError):
                    raise DottedSignAPIError(resp.status_code, error_message=resp.text)

            except requests.exceptions.RequestException as e:
                last_error = e
                if attempt < self.max_retries:
                    wait = 2 ** attempt
                    self.log(f"⏳ 連線錯誤，{wait} 秒後重試 ({attempt+1}/{self.max_retries})...")
                    time.sleep(wait)
                    continue
                raise DottedSignAPIError(0, error_message=f"連線失敗: {str(e)}")

        raise DottedSignAPIError(0, error_message=f"重試次數已達上限: {str(last_error)}")

    # ── 便利方法 ────────────────────────────────────────────────────────────

    def get(self, path, params=None, **kwargs):
        return self._request("GET", path, params=params, **kwargs)

    def post(self, path, payload=None, **kwargs):
        return self._request("POST", path, payload=payload, **kwargs)

    def put(self, path, payload=None, **kwargs):
        return self._request("PUT", path, payload=payload, **kwargs)

    def patch(self, path, payload=None, **kwargs):
        return self._request("PATCH", path, payload=payload, **kwargs)

    def delete(self, path, payload=None, **kwargs):
        return self._request("DELETE", path, payload=payload, **kwargs)

    def download(self, path, params=None, output_path=None):
        """下載二進制檔案（ZIP/PDF）"""
        resp = self._request("GET", path, params=params, accept="application/zip", stream=True)
        if output_path:
            os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
            with open(output_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            size_kb = os.path.getsize(output_path) / 1024
            self.log(f"✅ 下載完成 ({size_kb:.1f} KB) → {output_path}")
            return output_path
        return resp

    def output(self, data):
        """統一輸出：json_output=True 時輸出 JSON，否則由呼叫者自行處理"""
        if self.json_output:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        return data


def create_client_from_args(parser=None):
    """從 argparse 建立 Client 的共用方法"""
    import argparse
    if parser is None:
        parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="模擬執行，不實際發送請求")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="輸出格式")
    args, remaining = parser.parse_known_args()
    client = DottedSignClient(
        dry_run=args.dry_run,
        json_output=(args.format == "json"),
    )
    return client, args, remaining


if __name__ == "__main__":
    # 快速測試：列出 1 筆任務
    client = DottedSignClient()
    try:
        result = client.get("/sign_tasks/list", params={"per_page": 1})
        print("✅ API Client 運作正常！")
        print(json.dumps(result, ensure_ascii=False, indent=2)[:500])
    except DottedSignAPIError as e:
        print(f"❌ {e}")
