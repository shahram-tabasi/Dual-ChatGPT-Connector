# Dual ChatGPT Connector

A Windows-first local MCP bridge that uses two separate Playwright browser profiles to assist with handoffs between two ChatGPT web sessions.

## Important limitation

This project does **not** create a native connection between two ChatGPT accounts, and it does not make a personal ChatGPT Plus account expose custom MCP tools. The MCP server is consumed by a separate local MCP client (for example, an MCP-compatible desktop agent). It controls the two ChatGPT web sessions through visible browser UI.

The first version deliberately requires a person to sign in manually. It does not collect passwords, bypass login challenges, or automatically submit the returned answer into the source conversation. It can stage the answer in the first account's composer for review.

Browser UI changes can break selectors. Use only with accounts you own and review the service terms before enabling browser automation.

## Features (v0.1)

- Two isolated persistent Chromium profiles: account 1 and account 2.
- Manual sign-in through visible browser windows.
- MCP tools to open sessions, check status, delegate a prompt to account 2, and stage its answer in account 1.
- SQLite task history.
- No API key or OpenAI API billing required; ChatGPT web access remains subject to your Plus subscriptions and normal product limits.

## Requirements

- Windows 10/11
- Python 3.11+ (Python 3.13 is suitable)
- An MCP-compatible local client

## Install

PowerShell:

```powershell
git clone https://github.com/shahram-tabasi/Dual-ChatGPT-Connector.git
cd Dual-ChatGPT-Connector
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
playwright install chromium
```

## Run the MCP server

```powershell
python -m dual_chatgpt_connector
```

Configure your MCP client to launch that command using the absolute path to the repository's virtual-environment Python executable. Example configuration:

```json
{
  "mcpServers": {
    "dual-chatgpt-connector": {
      "command": "C:\\path\\to\\Dual-ChatGPT-Connector\\.venv\\Scripts\\python.exe",
      "args": ["-m", "dual_chatgpt_connector"],
      "cwd": "C:\\path\\to\\Dual-ChatGPT-Connector"
    }
  }
}
```

## First use

1. Start the MCP server from your MCP client.
2. Call `open_account_sessions`.
3. Sign in manually in the two separate browser windows. Keep the windows open.
4. Call `get_connector_status` to verify both sessions.
5. Call `delegate_to_account_2` with the task.
6. Review the returned answer.
7. Optionally call `stage_answer_in_account_1` to place the answer in account 1's message composer. Review and press Send yourself.

## MCP tools

- `open_account_sessions`: opens two isolated browser profiles.
- `get_connector_status`: reports whether the two ChatGPT tabs are open.
- `delegate_to_account_2`: sends a prompt to account 2 and waits for its answer.
- `stage_answer_in_account_1`: fills account 1's composer without sending.
- `list_recent_tasks`: lists recent handoff records.

## Data and security

- Browser profiles are stored under `data/profiles/account1` and `data/profiles/account2`.
- Task metadata is stored in `data/bridge.sqlite3`.
- Do not share the profile folders: they contain authenticated browser session data.
- Do not commit `data/`, browser profiles, cookies, or local secrets.
- The server uses MCP stdio; do not expose it on a network port.

## Current limitations

- ChatGPT's web interface is not a stable automation API. Selectors may need maintenance.
- Login, CAPTCHA, MFA, and account security prompts must be completed manually.
- A response may time out if ChatGPT is busy or asks a follow-up question.
- The tool cannot make account 1's own ChatGPT model invoke this MCP server on a personal Plus plan. Account 1 is controlled through its browser session by the local MCP client.


## Shared project context and memory (v0.2)

The connector now also provides a persistent shared SQLite memory and project handoff record:

- `memory_set`, `memory_get`, `memory_search`, `memory_delete`
- `save_project_handoff`, `get_project_handoff`
- `delegate_to_account_2(prompt, project)` prepends the latest saved handoff for that project when one exists.

Both workflows see the same data **only when they use the same local database file** (`DUAL_CHATGPT_DATA` or the default `data/bridge.sqlite3`). This is shared application storage; it does not merge or synchronize ChatGPT's built-in Memories automatically. The models must be instructed by the MCP host to read and update these tools.

### Important Plus-plan boundary

A personal ChatGPT Plus web account cannot be assumed to load this local custom MCP server as a native tool. This repository provides an MCP server for an MCP-compatible host, and browser automation for the two signed-in web sessions. Therefore, a separate local MCP host/orchestrator is needed to invoke the tools and pass context to the browser sessions. It cannot make one Plus account's native ChatGPT model directly invoke the other account's native model from inside chat.openai.com.

For reliable project continuity, save a handoff at the end of a work session (summary, decisions, next steps), then pass the project name when delegating. Shared memory is not automatic: explicitly save durable facts and retrieve relevant entries before work.
