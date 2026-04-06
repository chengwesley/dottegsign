#!/usr/bin/env python3.12
"""
DottedSign MCP Server
=======================
Model Context Protocol 伺服器，將 DottedSign 自動化能力暴露給任何 MCP 客戶端
（Claude Desktop、VS Code Copilot、其他 AI Agent 等）。

啟動方式：
  python3.12 mcp_server.py

claude_desktop_config.json 設定：
  {
    "mcpServers": {
      "dottedsign": {
        "command": "python3.12",
        "args": ["/path/to/dottegsign/mcp_server.py"]
      }
    }
  }
"""

import os
import sys
import json

# 確保 scripts 目錄在 path 中
SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "scripts")
sys.path.insert(0, SCRIPTS_DIR)

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent
    HAS_MCP = True
except ImportError:
    HAS_MCP = False

from api_client import DottedSignClient, DottedSignAPIError


def create_server():
    """建立 MCP Server 並註冊所有工具"""
    server = Server("dottedsign")

    @server.list_tools()
    async def list_tools():
        return [
            Tool(
                name="list_templates",
                description="列出所有可用的簽署範本",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "per_page": {"type": "integer", "default": 10, "description": "每頁筆數"},
                    },
                },
            ),
            Tool(
                name="get_task_status",
                description="查詢簽署任務的狀態與詳細進度",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "task_id": {"type": "integer", "description": "任務 ID"},
                    },
                    "required": ["task_id"],
                },
            ),
            Tool(
                name="list_tasks",
                description="列出簽署任務（可篩選狀態）",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "status": {"type": "string", "description": "篩選狀態: waiting, completed, voided, declined, expired"},
                        "per_page": {"type": "integer", "default": 10},
                    },
                },
            ),
            Tool(
                name="send_from_template",
                description="使用範本發送簽署任務",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "template_id": {"type": "integer", "description": "範本 ID"},
                        "signer_name": {"type": "string", "description": "簽署人姓名"},
                        "signer_email": {"type": "string", "description": "簽署人 Email"},
                        "file_name": {"type": "string", "description": "任務名稱（選填）"},
                    },
                    "required": ["template_id", "signer_name", "signer_email"],
                },
            ),
            Tool(
                name="send_reminder",
                description="催簽：對等待中的任務發送提醒",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "task_id": {"type": "integer", "description": "任務 ID"},
                    },
                    "required": ["task_id"],
                },
            ),
            Tool(
                name="download_signed",
                description="下載已完成簽署的文件（ZIP 格式，含 PDF）",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "task_id": {"type": "integer", "description": "任務 ID"},
                        "output_dir": {"type": "string", "default": "./downloads", "description": "儲存目錄"},
                    },
                    "required": ["task_id"],
                },
            ),
            Tool(
                name="void_task",
                description="作廢簽署任務",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "task_id": {"type": "integer", "description": "任務 ID"},
                        "void_reason": {"type": "string", "description": "作廢原因"},
                    },
                    "required": ["task_id"],
                },
            ),
            Tool(
                name="get_audit_trail",
                description="取得任務的稽核軌跡（簽署時間、IP、裝置等）",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "task_id": {"type": "integer", "description": "任務 ID"},
                    },
                    "required": ["task_id"],
                },
            ),
            Tool(
                name="create_public_form",
                description="建立公開表單（不限人數簽收，如員工手冊簽收）",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "template_id": {"type": "integer", "description": "範本 ID"},
                        "form_name": {"type": "string", "description": "表單名稱"},
                        "description": {"type": "string", "description": "表單說明"},
                        "goal_num": {"type": "integer", "default": -1, "description": "目標簽收數 (-1=不限)"},
                    },
                    "required": ["template_id", "form_name"],
                },
            ),
            Tool(
                name="monitor_contracts",
                description="掃描合約到期預警：哪些合約即將到期或已到期",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "alert_days": {"type": "integer", "default": 30, "description": "預警天數窗口"},
                    },
                },
            ),
            Tool(
                name="analyze_contract",
                description="下載並提取已簽合約的文字內容，供 AI 進一步分析",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "task_id": {"type": "integer", "description": "任務 ID"},
                    },
                    "required": ["task_id"],
                },
            ),
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict):
        client = DottedSignClient(json_output=True)
        try:
            result = _execute_tool(client, name, arguments)
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        except DottedSignAPIError as e:
            return [TextContent(type="text", text=json.dumps({
                "error": True,
                "status_code": e.status_code,
                "error_code": e.error_code,
                "error_message": e.error_message,
                "error_key": e.error_key,
            }, ensure_ascii=False, indent=2))]
        except Exception as e:
            return [TextContent(type="text", text=json.dumps({
                "error": True,
                "message": str(e),
            }, ensure_ascii=False, indent=2))]

    return server


def _execute_tool(client, name, args):
    """執行對應的工具"""

    if name == "list_templates":
        return client.get("/templates/list", params={
            "per_page": args.get("per_page", 10),
        })

    elif name == "get_task_status":
        return client.get("/sign_tasks", params={
            "task_id": args["task_id"],
        })

    elif name == "list_tasks":
        params = {"per_page": args.get("per_page", 10)}
        if args.get("status"):
            params["status"] = args["status"]
        return client.get("/sign_tasks/list", params=params)

    elif name == "send_from_template":
        payload = {
            "template_id": args["template_id"],
            "stages": [{
                "name": args["signer_name"],
                "email": args["signer_email"],
            }],
        }
        if args.get("file_name"):
            payload["file_name"] = args["file_name"]
        return client.post("/sign_tasks/quick_create", payload=payload)

    elif name == "send_reminder":
        return client.post("/sign_tasks/resend", payload={
            "task_id": args["task_id"],
        })

    elif name == "download_signed":
        output_dir = args.get("output_dir", "./downloads")
        output_path = os.path.join(output_dir, f"task_{args['task_id']}_signed.zip")
        path = client.download("/sign_tasks/download", params={
            "task_id": args["task_id"],
            "file_types": "task,audit_trail",
        }, output_path=output_path)
        return {"downloaded": path}

    elif name == "void_task":
        payload = {"task_id": args["task_id"]}
        if args.get("void_reason"):
            payload["void_reason"] = args["void_reason"]
        return client.post("/sign_tasks/void", payload=payload)

    elif name == "get_audit_trail":
        from get_audit_trail import get_audit_trail
        events = get_audit_trail(client, args["task_id"])
        return {"task_id": args["task_id"], "total_events": len(events), "events": events}

    elif name == "create_public_form":
        from create_public_form import create_public_form as _create_form
        return _create_form(
            client,
            template_id=args["template_id"],
            form_name=args["form_name"],
            description=args.get("description"),
            goal_num=args.get("goal_num", -1),
        )

    elif name == "monitor_contracts":
        from contract_monitor import scan_tasks_for_expiry
        return scan_tasks_for_expiry(client, alert_days=args.get("alert_days", 30))

    elif name == "analyze_contract":
        from analyze_contract import download_task_pdf, extract_text_from_pdf, get_task_metadata
        import tempfile
        task_meta = get_task_metadata(client, args["task_id"])
        with tempfile.TemporaryDirectory() as tmp:
            pdfs = download_task_pdf(client, args["task_id"], tmp)
            extractions = [extract_text_from_pdf(p) for p in pdfs]
        return {
            "task_id": args["task_id"],
            "task_metadata": task_meta,
            "documents": extractions,
        }

    else:
        return {"error": f"Unknown tool: {name}"}


async def main():
    if not HAS_MCP:
        print("❌ MCP SDK 未安裝。請執行: pip install mcp")
        print()
        print("或者，可以不安裝 MCP 直接使用各個獨立腳本。")
        sys.exit(1)

    server = create_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
