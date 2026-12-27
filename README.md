# SOA assignment: mini Synapse, MCP servers and agents

| Folder | Content |
|---|---|
| `mini_synapse/` | A small service bus based on the architecture of Apache Synapse |
| `demo/` | Two demo services: orders (JSON) and inventory (XML) |
| `mcp_agents/` | Two MCP servers and two agents that complete an order together |
| `tests/` | Automated tests |
| `wso2/` | The sample API that was deployed on WSO2 Integrator: MI |

## Run on Windows

Double-click `run-demo.bat`, or in the VS Code terminal:

```bat
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -v
.venv\Scripts\python run_demo.py
```

Your own requests: `.venv\Scripts\python run_demo.py "I want to buy 3 x MOUSE"`

Python 3.10 or newer is needed. Ports 8280, 9001 and 9002 must be free. Server logs are in `logs/`.

## Language model

To let a language model decide for the agents, copy `.env.example` to `.env` and set `LLM_BASE_URL`,
`LLM_API_KEY` and `LLM_MODEL`. Any OpenAI-compatible API with tool calling works; it was tested with
`gpt-4o-mini` on AvalAI. `LLM_SECONDS_BETWEEN_CALLS` spaces the calls out for accounts with a low rate limit.
Requests can then be written freely and in any language.

Without a key the agents follow fixed offline rules (`SalesRules`, `WarehouseRules`), not a language model.
Never commit `.env`.
