# DottedSign Automation Skill for Claude Code

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![DottedSign API](https://img.shields.io/badge/API-DottedSign-orange.svg)](https://developer.dottedsign.com/)

A Claude Code Skill that integrates [DottedSign](https://www.dottedsign.com) e-signature capabilities into your AI workflows. Covers the full signing lifecycle — from sending and tracking to downloading signed documents and exporting audit trails.

---

## Features

| Capability | Description |
|---|---|
| Template Mode | Send signing tasks using pre-built DottedSign templates |
| PDF Direct Mode | Upload any local PDF and send for signature immediately |
| Batch Send | Send to multiple recipients from a CSV file |
| Task Tracking | Query task status by ID or filter by state |
| Reminders | Re-send signing reminders to pending signers |
| Download & Archive | Download signed documents (PDF + Audit Trail ZIP) |
| Void Tasks | Cancel single or all pending tasks |
| Audit & Compliance | Export audit trails and compliance reports (CSV/JSON) |
| Public Forms | Create one-to-many signing links |
| Contract Intelligence | Monitor expiring contracts, extract and analyze contract text |
| Webhook Support | Event-driven automation for completed, declined, expired tasks |

---

## Requirements

- Python 3.10+
- DottedSign account with API access (OAuth2 credentials)
- Claude Code CLI

Install dependencies:

```bash
pip install requests python-dotenv flask pdfminer.six
```

---

## Setup

**1. Configure credentials**

```bash
cp .env.example .env
```

Edit `.env` and fill in your DottedSign credentials:

```
CLIENT_ID=your_client_id
CLIENT_SECRET=your_client_secret
DOTTEDSIGN_TEMPLATE_ID=your_template_id   # optional, for template mode
```

> Get your `CLIENT_ID` and `CLIENT_SECRET` from the [DottedSign Developer Portal](https://developer.dottedsign.com).

**2. Get an API Token**

```bash
python3 scripts/get_token.py
```

This will fetch a token and write it to your `.env` automatically.

**3. Load the Skill in Claude Code**

Place this repository under your Claude Code skills directory:

```
.agent/skills/dottegsign/
```

Claude Code will automatically load `SKILL.md` and activate the skill.

---

## Usage

Once loaded, simply tell Claude what you want to do in natural language:

> "Send the onboarding agreement to john@example.com"

> "Check if the contract was signed"

> "Remind the signer to sign"

> "Download the signed document for task 12345"

> "Export compliance report for Q1 2026"

Claude will select the correct script and mode automatically.

---

## Scripts Reference

| Script | Description |
|---|---|
| `get_token.py` | Fetch and save an API access token |
| `list_templates.py` | List available signing templates |
| `send_recruitment_task.py` | Send a task using a template |
| `interactive_wizard.py` | Interactive wizard (template or PDF mode) |
| `batch_send.py` | Batch send from CSV file |
| `list_tasks.py` | List or query signing tasks |
| `resend_reminder.py` | Send a signing reminder |
| `download_archive.py` | Download signed documents |
| `void_task.py` | Void/cancel a task |
| `get_audit_trail.py` | Get audit trail for a task |
| `export_compliance_report.py` | Export compliance report by date range |
| `create_public_form.py` | Create a public signing form |
| `list_public_forms.py` | List public forms |
| `download_form_csv.py` | Download form submission list |
| `contract_monitor.py` | Alert on expiring contracts |
| `analyze_contract.py` | Extract and analyze contract text |
| `webhook_server.py` | Start a webhook event listener |
| `api_client.py` | Shared API client (auto token refresh, retry) |

---

## PDF Direct Mode

Send any PDF for signature without a template:

```bash
python3 scripts/interactive_wizard.py \
  --file /path/to/contract.pdf \
  --email signer@example.com \
  --name "Jane Smith" \
  --task_name "Service Agreement" \
  --days 7
```

---

## Batch Send

Prepare a CSV file:

```csv
email,name,unit,start_date
alice@example.com,Alice Chen,Engineering,2026-05-01
bob@example.com,Bob Lin,Marketing,2026-05-01
```

Then run:

```bash
python3 scripts/batch_send.py --csv recipients.csv --days 14
```

Use `--dry-run` to preview without sending.

---

## Webhook

Start a local webhook server to react to signing events automatically:

```bash
python3 scripts/webhook_server.py --port 5678
```

Expose to the internet (e.g. for DottedSign callback):

```bash
npx localtunnel --port 5678
```

Set `WEBHOOK_SECRET` (32+ chars) in `.env` first, and register the webhook URL as `https://<tunnel>/webhook?token=<WEBHOOK_SECRET>`. Requests without the correct token get 401 (except the `/` health check).

Supported events: `task.completed`, `task.declined`, `task.expired`, `task.voided`, `stage.signed`, `stage.declined`.

---

## MCP Server

This skill also ships with an MCP server (`mcp_server.py`) for use with Claude Desktop or other MCP-compatible clients.

Add to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "dottedsign": {
      "command": "python3",
      "args": ["/path/to/dottegsign/mcp_server.py"]
    }
  }
}
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `CLIENT_ID` | Yes | DottedSign OAuth2 Client ID |
| `CLIENT_SECRET` | Yes | DottedSign OAuth2 Client Secret |
| `DOTTEDSIGN_API_KEY` | Auto | Access token (written by `get_token.py`) |
| `DOTTEDSIGN_USER_TOKEN` | Optional | User-level token (required for reminders) |
| `DOTTEDSIGN_TEMPLATE_ID` | Optional | Default template ID for template mode |

---

## License

MIT
