# HauseAgentNaija Crew

Welcome to the HauseAgentNaija Crew project, powered by [crewAI](https://crewai.com). This template is designed to help you set up a multi-agent AI system with ease, leveraging the powerful and flexible framework provided by crewAI. Our goal is to enable your agents to collaborate effectively on complex tasks, maximizing their collective intelligence and capabilities.

## Installation

Ensure you have Python >=3.10 <3.14 installed on your system. This project uses [UV](https://docs.astral.sh/uv/) for dependency management and package handling, offering a seamless setup and execution experience.

First, if you haven't already, install uv:

# HauseAgentNaija Crew

HauseAgentNaija is a multi-agent project built on top of crewAI. It focuses on collecting, matching, checking, and reporting housing listings for Nigerian cities. This README documents setup, the included EstateIntel tool, test instructions, and rate-limit guidance for free plans.

## Quick setup

1. Install Python 3.10–3.13. The workspace used Python 3.13 in this environment.
2. Create and activate a virtual environment (recommended).
3. Install dependencies used during development:

```powershell
& "C:/Program Files/Python313/python.exe" -m pip install -r requirements.txt
```

If `requirements.txt` does not exist, install at least:

```powershell
& "C:/Program Files/Python313/python.exe" -m pip install requests python-dotenv pytest pydantic
```

4. Create a `.env` file in the project root with keys. Example (you already have one):

```properties
ESTATE_INTEL_API_KEY=your_secret_key_here
# Other keys (if used): MODEL=..., GEMINI_API_KEY=...
```

## Project layout (important files)

- `src/hause_agent_naija/` — main package
- `src/hause_agent_naija/tools/estate_intel_tool.py` — the Estate Intel integration tool
- `src/hause_agent_naija/config/agents.yaml` — agent definitions (Nigerian-focused)
- `src/hause_agent_naija/config/tasks.yaml` — task definitions (Nigerian-focused)
- `src/hause_agent_naija/main.py` — small runner for the crew
- `tests/` — unit tests and helper scripts

## EstateIntelTool (usage)

The project includes `EstateIntelTool` at `src/hause_agent_naija/tools/estate_intel_tool.py`.
Key points:
- Reads API key from `.env` (`ESTATE_INTEL_API_KEY`) or accepts `api_key` as an override.
- Default endpoint used: `GET https://api.estateintel.com/locations` with header `API-KEY: <key>` and `sector=residential`.
- Input schema fields supported (via `args_schema`):
	- `query` (required): match area name or city
	- `api_key` (optional): override env key
	- `sector` (optional): e.g., `residential` or `land`
	- `country_code` (optional): e.g., `NG`
	- `slug` (optional): area slug to match exactly
	- `limit` (optional): max number of results returned

Example programmatic use (from Python code in this repo):

```python
from hause_agent_naija.tools.estate_intel_tool import EstateIntelTool

tool = EstateIntelTool()
result = tool._run(query='Lagos', sector='residential', country_code='NG', limit=10)
print(result)
```

Notes:
- The tool will try a few retries on 429 responses (simple exponential backoff). If you are on the free plan, keep requests conservative.
- The tool is backward-compatible with a previous `results`-based payload shape and also supports the `/locations` response structure.

## Tests

Run all tests with:

```powershell
& "C:/Program Files/Python313/python.exe" -m pytest -q
```

There are unit tests in `tests/` that mock `requests.get`. They validate success, non-JSON responses, and exception handling.

## Running a quick live request

There is a small helper script `tests/live_estate_request.py` which loads `.env` and calls the tool. Run it with:

```powershell
& "C:/Program Files/Python313/python.exe" "c:/Users/LAPTECH/hause_agent_naija/tests/live_estate_request.py"
```

This script will print the results or the error/HTTP status. Be mindful of rate limits on a free plan.

## Config changes made

- `agents.yaml` and `tasks.yaml` were updated to use Nigeria-focused roles, goals, and expected outputs.
- The `estate_intel_tool` is referenced under the `housing_data_scraper` agent in `config/agents.yaml`.

If you want agents to receive the instantiated tool at runtime rather than only via YAML, we'll need to update `crew.py` or `main.py` to inject the `EstateIntelTool()` object into the agent builder.

## Rate limits and best practices (free plan)

- Avoid frequent polling; batch queries when possible.
- Use the `limit` and `sector` params to reduce response size.
- The tool includes a simple retry-on-429 strategy (3 attempts with exponential backoff). For heavy use, implement a token-bucket limiter or coordinate requests across workers.

## Next steps you might want

- Wire the tool into the crew runtime so agents receive the instantiated `estate_tool` object programmatically.
- Add more endpoint support (residential prices, land prices, growth rates) and relevant input fields.
- Add persistent caching of API responses to avoid re-querying the same location often.

If you'd like, I can make any of the above changes next and add example usage inside `main.py` or `crew.py`.

## Presentation & Demo notes

- Use `MOCK_MODE=1` to demo the Streamlit app without consuming API/LLM quota. Example:

```powershell
$env:MOCK_MODE='1'; streamlit run streamlit_app.py
```

- The demo flow shows fetched listings as a table, then a generated report with a short summary and an expandable full markdown report (downloadable as `report.md`).

## Pre-push checklist (recommended)

1. Run unit tests and linting locally:

```powershell
& "C:/Program Files/Python313/python.exe" -m pytest -q
# optional: run a linter such as ruff or flake8
```

2. Verify Streamlit demo in mock mode and, if needed, in live mode with a throwaway API key.

3. Remove any sensitive keys from `.env` or ensure `.env` is not committed to git.

4. Add a short `CHANGELOG.md` entry if the commit introduces API/behavior changes.

## Suggested GitHub additions before pushing

- `requirements.txt` or `pyproject.toml` with pinned dev dependencies (pytest, streamlit, pandas, python-dotenv). If you prefer Poetry/UV, include recommended lockfile instructions.
- `ISSUE_TEMPLATE.md` for bug reports and feature requests so demo feedback is captured.
- A small `CONTRIBUTING.md` with how to run tests and local dev notes.

If you want, I can create `requirements.txt`, add a `.gitignore` entry for `.env`, and draft `CONTRIBUTING.md` now.
