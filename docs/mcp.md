# SakhiSahay as an MCP server

SakhiSahay exposes its features as [Model Context Protocol](https://modelcontextprotocol.io) tools, so an MCP
client such as Claude Desktop can use her own SakhiSahay data and the app's cited health answers in a
conversation. The server is `backend/app/mcp_server.py`.

## Tools

| Tool | What it returns | API call |
|---|---|---|
| `cycle_overview` | Logged periods, cycle statistics, insights and the next-period prediction with its 80% range | `GET /api/insights` |
| `recent_symptoms` | Symptoms logged in the last N days (notes left out) | `GET /api/tracker/symptoms` |
| `ask_health_question` | The app's answer with its triage level and cited sources | `POST /api/chat` |
| `health_sources` | The curated sources the app answers from | `GET /api/knowledge/sources` |
| `helplines` | 108, 112, 181 and other Indian helplines | `GET /api/doctors/helplines` |
| `find_doctor` | eSanjeevani, Practo and nearby clinic options for a city | `GET /api/doctors/options` |
| `jan_aushadhi_lookup` | Whether a prescribed medicine is on the Jan Aushadhi generic list, and how to find a Kendra | `GET /api/medicines/jan-aushadhi` |

## Safety and privacy design

| Rule | How it is enforced |
|---|---|
| The MCP client cannot skip safety triage | The server is a thin client over the app's HTTP API. Every question goes through `/api/chat`, so triage, relevance gates and citation checks run exactly as in the app. The server's instructions tell the client to pass urgent guidance on unchanged. |
| Read-only | No tool creates, edits or deletes a record; the only POST is the question itself (tested). |
| Records stay on this computer | The API address must be loopback (`127.0.0.1`, `localhost`, `::1`); anything else is refused (tested). |
| No model unless asked | Questions are sent with Live AI off and without her tracker summary, unless the call sets `use_live_ai`. |
| Private notes stay private | `recent_symptoms` returns date, symptom and severity only. |

The MCP client itself (for example Claude Desktop) does see what the tools return, so connect only a client you
trust with that information.

## Set up with Claude Desktop (macOS)

1. Install the dependency into the backend environment:
   ```bash
   cd ~/Desktop/SakhiSahay-main/backend
   source .venv/bin/activate
   pip install "mcp>=1.9,<2"
   ```
2. Start the SakhiSahay backend as usual (`uvicorn app.main:app --port 8000`).
3. In Claude Desktop open Settings, Developer, Edit Config, and add:
   ```json
   {
     "mcpServers": {
       "sakhisahay": {
         "command": "/Users/siddarth/Desktop/SakhiSahay-main/backend/.venv/bin/python",
         "args": ["-m", "app.mcp_server"],
         "env": { "PYTHONPATH": "/Users/siddarth/Desktop/SakhiSahay-main/backend" }
       }
     }
   }
   ```
4. Restart Claude Desktop. The SakhiSahay tools appear in the tools menu.

Try: "Using SakhiSahay, when is my next period likely?", "What does SakhiSahay say about iron-rich Indian foods?",
or "Is metformin on the Jan Aushadhi list?".

`SAKHISAHAY_API` changes the API address (default `http://127.0.0.1:8000`); it must stay on this computer.

## Tests

`backend/tests/test_mcp_server.py`: loopback-only address check, tool output shape, notes never returned,
questions sent with Live AI and tracker context off, only reads plus the question, a clear message when the API
is down, and the registered tool list. A stdio handshake (`initialize`, `list_tools`, `call_tool`) was also
checked against a running server process.
