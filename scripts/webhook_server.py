#!/usr/bin/env python3
"""
DottedSign Webhook 伺服器 (Webhook Server)
=============================================
Flask 微服務，接收 DottedSign Webhook 並自動觸發對應動作。

Usage:
  python3 webhook_server.py                          # 預設 port 5678
  python3 webhook_server.py --port 8080              # 自訂 port
  python3 webhook_server.py --tunnel                 # 自動啟動 localtunnel

setup:
  pip install flask

DottedSign 後台設定：
  1. 登入 DottedSign → 設定 → Webhook
  2. 填入 Webhook URL（如 https://xxx.loca.lt/webhook?token=<WEBHOOK_SECRET>）
  3. 選擇要接收的事件類型
"""

import os
import sys
import json
import hmac
import argparse
from datetime import datetime

try:
    from flask import Flask, request, jsonify
except ImportError:
    print("❌ 請先安裝 Flask: pip install flask")
    sys.exit(1)

from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(__file__))
from webhook_handlers import dispatch_event

app = Flask(__name__)

# Shared secret required on every endpoint except health check.
# Behind localtunnel all requests come from 127.0.0.1, so IP checks are useless.
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")


def authorized():
    token = request.args.get("token") or request.headers.get("X-Webhook-Token", "")
    return bool(WEBHOOK_SECRET) and hmac.compare_digest(token, WEBHOOK_SECRET)


@app.before_request
def require_token():
    if request.path != "/" and not authorized():
        return jsonify({"error": "Unauthorized"}), 401


@app.route("/", methods=["GET"])
def health_check():
    """根路由 — DottedSign URL 驗證用（必須回傳 200）"""
    return jsonify({
        "status": "ok",
        "service": "DottedSign Webhook Server",
        "timestamp": datetime.now().isoformat(),
    }), 200


@app.route("/webhook", methods=["POST"])
def webhook():
    """接收 DottedSign Webhook 事件"""
    try:
        payload = request.get_json(force=True)
    except Exception:
        return jsonify({"error": "Invalid JSON"}), 400

    # 解析事件
    event_type = payload.get("event_type") or payload.get("event") or payload.get("type", "unknown")
    task_id = (
        payload.get("task_id")
        or payload.get("data", {}).get("task_id")
        or "unknown"
    )
    event_data = payload.get("data", payload)

    print(f"\n{'─' * 60}")
    print(f"📩 [{datetime.now().strftime('%H:%M:%S')}] 收到 Webhook: {event_type} (Task #{task_id})")

    # 分派處理
    result = dispatch_event(event_type, task_id, event_data)

    print(f"{'─' * 60}")

    return jsonify({"received": True, "result": result}), 200


@app.route("/webhook/test", methods=["GET"])
def webhook_test():
    """測試端點 — 模擬一個 completed 事件"""
    from webhook_handlers import handle_completed
    print("\n🧪 [TEST] 模擬 task.completed 事件")
    result = handle_completed("TEST_001", {"test": True})
    return jsonify({"test": True, "result": result}), 200


@app.route("/events", methods=["GET"])
def list_events():
    """查看最近的 Webhook 事件日誌"""
    log_path = os.environ.get(
        "WEBHOOK_LOG_PATH",
        os.path.join(os.path.dirname(__file__), "../../../../webhook_events.json"),
    )
    if os.path.exists(log_path):
        with open(log_path, "r", encoding="utf-8") as f:
            events = json.load(f)
        return jsonify({"total": len(events), "events": events[-20:]}), 200
    return jsonify({"total": 0, "events": []}), 200


def main():
    parser = argparse.ArgumentParser(description="DottedSign Webhook 伺服器")
    parser.add_argument("--port", type=int, default=5678, help="監聽埠號 (預設: 5678)")
    parser.add_argument("--host", default="127.0.0.1", help="監聽地址 (預設: 127.0.0.1)")
    parser.add_argument("--debug", action="store_true", help="啟用 Flask debug 模式")
    args = parser.parse_args()

    if len(WEBHOOK_SECRET) < 32:
        print("❌ 請先在 .env 設定 WEBHOOK_SECRET（至少 32 字元），例如：")
        print("   python3 -c \"import secrets; print(secrets.token_urlsafe(32))\"")
        sys.exit(1)

    print("╔══════════════════════════════════════════════════════════════╗")
    print("║   🔔 DottedSign Webhook 伺服器                              ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print(f"  📡 監聽: http://{args.host}:{args.port}/webhook?token=<WEBHOOK_SECRET>")
    print(f"  🏥 健康檢查: http://{args.host}:{args.port}/")
    print(f"  🧪 測試: http://{args.host}:{args.port}/webhook/test")
    print(f"  📋 事件日誌: http://{args.host}:{args.port}/events")
    print()
    print("  💡 提示: 使用 localtunnel 暴露至公網：")
    print(f"     npx localtunnel --port {args.port}")
    print()

    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
