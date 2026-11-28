# Digital transformation roadmap dashboard

This local prototype accepts a company case and displays a roadmap with phases, owners, budgets, KPIs, source excerpts, and agent summaries. It runs with Python 3.10+ and uses only the Python standard library.

## Run the demo

On Windows, double-click **Start-Dashboard.cmd**. It picks an available port and opens your default browser. Keep the launcher window open while using the dashboard.

To start manually from this folder:

```powershell
python server.py
```

Open http://127.0.0.1:8000, select **Load sample**, then **Generate roadmap**. Expand **Evidence and sources** and **Agent stages and models** to see what supports the recommendations. Press Ctrl+C in the terminal to stop. If port 8000 is busy, use `python server.py --port 8001` and open the printed address.

Demo mode returns a fixed, illustrative bike shop roadmap for every valid input. It uses no API keys or models and makes no external calls.

## API

| Method and path | Behavior |
| --- | --- |
| `GET /api/health` | Returns the service status and current mode. |
| `POST /api/roadmaps` | Accepts JSON with a `business_case` string (1–20,000 characters after trimming). Returns a roadmap and a `mode` of `demo` or `live`. |

```powershell
$body = @{ business_case = "A bike shop wants to digitize repair bookings." } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/roadmaps -ContentType application/json -Body $body
```

Errors use `{"error":"message"}`. The API returns 400 for invalid input, 413 for oversized requests, 415 for the wrong content type, and 502 if the connected generator fails.

## Connect the team pipeline

Proposed handoff for Ashwini and Lavish. Clémence's retrieval component feeds evidence into Ashwini's pipeline. The dashboard calls that pipeline through one Python function.

1. Expose an importable synchronous function, for example `team_pipeline.generate_roadmap(business_case: str) -> dict`. If the pipeline uses a different shape, write a small wrapper that converts its output.
2. Return the fields below. See [sample_roadmap.json](sample_roadmap.json) for a complete example. Rendered fields are strings, except for the listed arrays.

| Field | Shape |
| --- | --- |
| `summary` | Short roadmap summary |
| `initiatives` | Array with `title`, `phase`, `objective`, `owner`, `budget`, `kpi`, and `source_ids` (array of source IDs) |
| `sources` | Array with `id`, `title`, and `excerpt` |
| `stages` | Array with `name`, `model`, and `summary` |

Use matching source IDs, actual source excerpts, and actual model names. Return empty arrays where evidence or stage details are unavailable. The adapter adds the response mode. Keep provider credentials in environment variables. If the pipeline uses shared mutable state, synchronize access inside the wrapper because the server can receive concurrent requests.

3. Install the pipeline's dependencies, set the adapter, and restart.

```powershell
$env:ROADMAP_GENERATOR = "team_pipeline:generate_roadmap"
python server.py
```

To return to demo mode, stop the server, run `Remove-Item Env:ROADMAP_GENERATOR`, and restart. The server binds to localhost and is intended for a local class demo. With the live pipeline enabled, review what case data and source excerpts its model providers receive before using real company information.

## Final integration check

Generate roadmaps for two different cases and confirm the outputs reflect each case. Check that initiative source IDs match the evidence shown and that the stage panel reports the actual models used. Capture the final architecture, screenshots, and limitations once the team's pipeline is connected.
