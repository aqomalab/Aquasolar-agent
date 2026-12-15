# AquaSolar Agent — competition submission package

XMUM AI Agent Innovation Competition 2026.

AquaSolar Agent is an AI research agent for early-stage floating solar screening.
A user asks in plain language (English, Chinese or Malay); a language model chooses
allowlisted research tools; deterministic scientific code (pvlib, PyProj) does every
calculation; the agent returns an answer and a report listing sources, assumptions and
missing evidence.

## How to run the prototype (Windows 10/11)
1. Install Python 3.12 from python.org and tick "Add python.exe to PATH".
2. Double-click `Start Agent.cmd`. The first start installs the scientific packages from the
   internet (a few minutes). AquaSolar then opens in a desktop window, or in your web browser
   at http://127.0.0.1:8765 if the desktop-window library is not installed. Keep the black
   window open while you use it.
3. The **Research workspace** works at once, with no account, key or model: describe a place
   and a size (for example "Find water bodies in Putrajaya for a 1 MWp floating solar
   project"), confirm the water boundary on the map, accept the assumptions and run.
4. The **Chat** page needs a language model: click **API key** at the bottom of the chat sidebar,
   paste a DeepSeek or Claude API key and click **Save key** (no restart needed). Keys starting
   with `sk-ant-` use Claude; any other key uses DeepSeek. The key is saved only on this computer.

Other systems: `pip install -r requirements.txt`, then `python app.py --open`.
Internet access is needed for maps (OpenStreetMap) and weather (NASA POWER / PVGIS).
On macOS, use Python from python.org; the program loads the certifi certificate bundle itself. If a
certificate error still appears, run "Install Certificates.command" in the Python folder.
If the public map servers are busy, the program says so and calculates nothing; wait a few minutes.
A step-by-step user manual with screenshots is provided with the submission.

## Two model modes
- Cloud (default for the demo): DeepSeek `deepseek-flash` or Anthropic Claude `claude-sonnet-5-5`,
  with your own key entered through the API key button (never share it). Usually one to two
  minutes per answer on the demo laptop.
- Local fallback: Qwen3 4B on llama.cpp, fully offline for the model (see LOCAL-SETUP.txt).
  Several minutes per answer on a CPU-only laptop.

## Interface
- Chat page with conversation history, tool activity and links to full assessment reports.
- Downloads per assessment: report as a web page (print to PDF), site table (CSV), audit file (JSON)
  and 8,760 hourly values with local time and UTC.
- Research workspace: one-sentence request, map selection of water bodies, assumptions,
  optional economics, result pages and a searchable list of saved assessments.
- "Sources & methods" window: formulas, every default value with its basis (literature,
  software default or project assumption) and every data source with its licence.

## Agent tools
- `search_waters` — find OpenStreetMap water bodies near a named place (Malaysia, China)
- `assess_water` — water area, capacity scenario and a full-year hourly PV simulation
- `assess_hydro_hybrid` — any country: size floating PV on a hydropower reservoir to the
  existing grid connection, with hourly curtailment for flexible and must-run hydro
- `list_assessments`, `get_assessment` — read saved results for follow-up questions
- `respond_to_user` — the final answer, or one short question when the place or size is missing
  (the tools refuse a size the user did not give)

## What is in this package
Source code (`aquasolar/`, `app.py`, `desktop.py`), web interface (`web/`), automated
tests (`tests/`), launch scripts, README, LOCAL-SETUP and VALIDATION records
(including the live end-to-end tests of 13–15 Dec 2026).

## What is deliberately NOT included
- Any API key, local model credentials, runtime profile keys, conversation history,
  cached data and saved runs.
- The local model weights (~2.5 GB) and llama.cpp runtime (see LOCAL-SETUP.txt).
- The machine-specific Python environment and offline wheel files.

## Run the tests
Python 3.12: `pip install -r requirements-lock.txt`, then
`python -m unittest discover -s tests -v` (110 tests) and `node tests/test_i18n.cjs`.

## Disclosure
Development assisted by Codex and Claude. Models: DeepSeek deepseek-flash or Anthropic
Claude Sonnet 5.5 (cloud APIs, user's own key), Qwen3 4B (local). Open-source components: llama.cpp, pywebview, Leaflet 1.9.4, pvlib,
PyProj, Shapely, pandas, NumPy. Data: OpenStreetMap (ODbL), NASA POWER, JRC PVGIS 5.3,
Crossref metadata. Questions and public tool results are sent to DeepSeek or Anthropic,
whichever key is entered, in cloud mode; no personal, non-public or confidential data is used. Results are screening
scenarios, not construction approvals.
