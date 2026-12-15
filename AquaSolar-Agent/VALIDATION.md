# Validation record — 2026-12-01

## Multilingual UI update — 2026-12-07

Added Simplified Chinese, English and Bahasa Melayu controls, with Chinese default and persistent browser preference. 248 English UI phrases have Chinese and Malay translations. Static HTML text audit found no unaccounted interface phrases. Dependency-free DOM contract tests passed for switching in both directions, original English restoration, local preference persistence, dynamic text updates, unchanged form values, preserved country option values and accessible pressed state. JavaScript syntax check passed. Scientific Python calculations are unchanged.

Rendered browser inspection was attempted but the browser service timed out. Visual layout and actual pointer/keyboard interaction remain unverified. Technical source material and exported original audit files are intentionally not translated, as stated in the UI.

Environment: Windows x64, Python 3.12.16. Dependency versions are pinned in requirements-lock.txt; compatible wheels are bundled for offline installation on Python 3.12 Windows x64.

## Automated checks

27 unittest cases passed. Coverage includes ellipsoidal area and polygon holes, capacity unit conversion, leap-year integration, missing/duplicate hourly data rejection, nonnegative clipped PV output, zero irradiance, analytical economic calculations, hydro accounting, prohibitions, unknown grid evidence, impossible project size, failed data retrieval, cancellation and synthetic-data labeling.

HTTP integration passed: a synthetic run returned seven sites and three complete-year modeled candidates; each hourly export contained 8,760 data rows. Report, site CSV, full JSON and hourly CSV downloads returned successfully. Static HTML/CSS/JavaScript routes returned successfully. Missing request token and missing assumption acknowledgment were rejected. JavaScript syntax passed `node --check`.

## Live-source observations

- NASA POWER: 2023 hourly UTC weather at latitude 2.95, longitude 101.7 returned 8,760 rows. Provider v2.10.5 identified MERRA2/SYN1DEG/POWER sources. GHI unit was Wh/m² per hourly interval, numerically equal to hourly mean W/m²; the adapter handles this explicitly.
- Running the PV model on that weather with a hypothetical 1 MWp system and the declared baseline assumptions returned 1,354.649 MWh/year pre-grid AC, 1,354.649 kWh/kWp, and DC-based capacity factor 0.154640. This is a software integration scenario, not observed FPV performance or a site recommendation.
- Overpass: window [2.90, 101.65, 2.98, 101.73] returned 61 closed water ways. OSM snapshot 2026-12-01T13:52:58Z. Coverage remains incomplete by design; relations are omitted.
- Crossref metadata endpoint responded successfully.

## Limits of verification

Browser automation could not complete a rendered UI session because its service timed out. Visual layout and click-through behavior have not been independently confirmed, although the HTTP workflow, generated artifacts and JavaScript syntax were checked.

PVGIS fallback, local Ollama planning and field-specific engineering/legal conclusions were not live-validated. No local language model is bundled. Synthetic examples are intentionally identified as simulated. These checks establish prototype operation, not scientific calibration or investment suitability.

Desktop delivery: isolated environment installed offline; all 27 tests and pip check passed again in the desktop directory. Desktop HTTP startup, synthetic run and all export endpoints passed. A clearly labeled synthetic example remains in local history.


## Map workflow validation — 2026-12-10

40 Python tests passed, including 13 new workflow tests: multilingual capacity extraction, ambiguous/missing inputs, geocoder-box separation from water polygons, area computation, invalid drawing rejection, window limits, provenance, boundary acknowledgment and imported-boundary end-to-end conclusions. JavaScript syntax and 317-phrase language contract tests passed.

Actual browser verification passed for Chinese request parsing, live Nominatim location selection, OSM basemap rendering, water discovery, candidate selection, confirmation, application to the form and live hourly modeling. An initial broad map search hit the 300-feature bound; zooming in returned candidates. Default navigation was subsequently adjusted to start at zoom 13 or closer.

Live integration scenario: Selangor Cyber Valley Lake OSM boundary area 58,853.222107 m²; hypothetical 0.1 MWp system; NASA POWER 2023 weather, 8,760 hours; modeled pre-grid AC 135.457188 MWh/year. The site remained needs_review with no construction recommendation. This is software integration evidence, not an independently verified shoreline or performance study, and is not evidence of administrative containment in Putrajaya.

Manual drawing, undo, required notes and backend area calculation were exercised with a clearly labeled synthetic UI-test triangle. The draft was discarded by reloading and never assessed or saved as a real water body. The new workflow was checked in Chinese and Malay; the original English labels remain the source strings. No JavaScript console errors were reported during the live workflow. The result page was visually inspected.

No Google API/imagery automation, complete regional inventory, satellite segmentation, measured stable-water area or automatic legal/engineering approval is claimed. Downloaded reports remain English originals.


## 2026-12-13 — Local conversation and desktop validation

- Installed AquaSolar 0.4.1 in the desktop Agent folder. AquaSolar.exe is a compiled
  local launcher for an independent pywebview/WebView2 window. The user confirmed
  the window opens after an initial startup error. Automated native-window checks
  repeatedly timed out; no automated visual sign-off is claimed.
- Qwen3 4B Q4_K_M runs on CPU through official llama.cpp b13171. Official Qwen chat
  template from https://huggingface.co/Qwen/Qwen3-4B/resolve/main/tokenizer_config.json
  enables non-thinking mode. Local inference uses a generated API credential,
  same-origin CORS, loopback binding and no built-in model-server web UI.
- 49 Python tests pass, covering calculations, tool-loop history, error handling,
  cancellation, missing models, path traversal, complete-turn context trimming and
  structured final responses. 334 translation phrases and JS syntax checks pass.
- Real local-model test read saved Putrajaya assessment using list_assessments and
  get_assessment, returning 238568 square metres and 1354.64 MWh/year, then correctly
  answered a follow-up about missing suitability evidence. Initial timings were
  approximately 601 seconds and 123 seconds on this 8 GB CPU-only computer.
- Final structured tool-loop test autonomously called search_waters. The public
  Overpass provider returned HTTP 502; the agent reported the evidence gap and did
  not invent an energy result. This attempt took about 274 seconds. It does not
  constitute successful fresh online discovery.
- Direct integration test of assess_water with the documented OSM snapshot from
  2026-12-10 and NASA hourly data produced a complete 8760-hour assessment, run
  f1a65b05c13a4942aa804dc916e9cc23: area 238567.921946 m2, scenario limit 1.19283961
  MWp, modeled capacity 1 MWp, annual pre-grid AC 1354.63962381 MWh. This used saved
  real public data, not synthetic geometry/weather or a fresh successful search.
- Installed API reports 0.4.1; model is ready; app and bundle return HTTP 200;
  unauthenticated chat writes return 403. Current new service is port 8768; desktop
  launcher chooses this version automatically when older services occupy ports.
- No clean-PC installer or public deployment was produced. Do not redistribute
  runtime credentials, profile keys, local conversations or machine-specific venv.


## 2026-12-13 — Hydro + floating PV shared-connection tool and English default

- New agent tool `assess_hydro_hybrid`: sizes floating PV on a hydropower reservoir to the
  grid connection the dam already has (C = hydro capacity). Reports the water limit
  (area x coverage x density), the grid-limited PV size min(C, water limit), and hourly PV
  curtailment at PV/C = 0.5, 1.0, 1.5 (plus an optional user PV size) for two bounding
  hydro dispatch cases: flexible (lake acts as a battery) and must-run (flat output).
  Hydro energy comes from a disclosed capacity-factor assumption (default 0.4), not from
  observed inflow. Results are saved in data/hydro-runs/.
- 8 new tests (tests/test_hydro.py): hand-checkable dispatch cases, connection never
  exceeded, flexible curtailment never above must-run, water vs grid limit, invalid input
  rejection, tool registration and an offline end-to-end run. Full suite: 57 tests pass
  (Linux, Python 3.12, pinned dependencies). Not yet run with live weather or the local
  model on the Windows demonstration computer.
- Interface now opens in English by default (competition requires English); Chinese and
  Malay remain one click away. i18n contract test updated and passing (334 phrases).
- Live check on the demonstration computer (13 Dec, 16:12): the local model chose
  search_waters on its own and the live OSM search succeeded, but the next model call
  (reading the search results) exceeded the 300 s limit and the job failed with
  TimeoutError. Fix: model time limit raised to 900 s, max answer length 700 -> 450 tokens,
  and search_waters now returns only the top 3 candidates with essential numbers, so the
  CPU-only model has much less to read. 57 tests still pass. Re-test pending after restart.
- Version 0.4.2 launcher: the desktop launcher previously reused any background server
  reporting version 0.4.1, so a restart could keep running old code. It now starts a new
  0.4.2 server on the next free port (8765-8771). Leaked model reasoning (text ending in
  </think>) is removed before display; local Qwen3 runs with /no_think.

## 2026-12-13 — Cloud model option (DeepSeek) and live end-to-end tests

- Model selection: if `cloud-api-key.txt` exists in the app folder, the agent uses DeepSeek
  (`deepseek-flash`, thinking disabled, tool_choice required, HTTPS only); otherwise it
  falls back to local Qwen3 4B. Optional `cloud-model.json` may change provider/model.
  The key file is git-ignored, never echoed in errors, and excluded from the submission
  package. 4 new tests (tests/test_cloud.py); full suite 62 tests pass.
- Live test 1 on the demonstration computer, DeepSeek: "Find water bodies in Putrajaya for
  a 1 MWp floating solar project and estimate the annual energy." The agent called
  search_waters (89 OSM polygons), then assess_water on the best area-fit candidate:
  238,568 m2, scenario limit 1.19 MWp, 1 MWp modelled, ~1,355 MWh/yr pre-grid AC
  (NASA POWER 2023, 8,760 h). Total time 52 s (local Qwen3 on CPU: ~9 min, one 300 s timeout).
- Live test 2, DeepSeek: Sirindhorn Dam, Thailand (15.1997, 105.4437; 36 MW hydro;
  capacity factor 0.29 from ~90 GWh/yr; reservoir 288 km2; 45 MW PV). The agent called
  assess_hydro_hybrid directly: water limit 2,880 MW, grid-limited PV 36 MW; 45 MW PV
  (PV/C 1.25) gives ~63,163 MWh/yr with 0 % curtailment (flexible hydro) to 2 % (must-run
  hydro); 54 MW: 0.1 % to 8 %. Consistent with EGAT choosing 45 MW PV on a 36 MW plant.
  Total time 56 s. Hydro inputs are public figures and an assumed capacity factor, not
  EGAT dispatch data.

## 2026-12-13 — Chat redesign and "Sources & methods" window (v0.4.3)

- Chat page rebuilt: one-line conversation history with a recoverable remove button
  (moves the file to data/chats-archive), centred conversation, rounded composer with
  Enter-to-send, and a safe Markdown renderer (HTML from the model is shown as text;
  checked with a script-injection test). Checked live in the desktop browser pane.
- New "Sources & methods" window (header button): formulas, every default value with its
  basis labelled as literature/standard, software default (PVWatts v5/v6, pvlib) or
  project assumption, and every data source with its licence. Project assumptions
  (eligible fraction 0.5, power density 100 W/m2, tilt, albedo, temperature coefficient,
  hydro capacity factor 0.4, connection = hydro capacity) are labelled as such.
- Live vague-question tests (DeepSeek): "Find water for floating solar." and "How much
  floating solar can a hydropower dam add?" — both answered in about 2 s with a
  clarifying question and no tool call or invented number.
- 63 Python tests and the 341-phrase i18n contract test pass.

## 2026-12-13 evening — v0.4.4 text fixes and 10-question agent test

- Interface: sidebar now "Research prototype · Version 0.4.4 · Cloud or local model";
  obsolete Ollama planner box replaced by a note that the research workspace uses no
  language model; evidence page labels chat-started runs as "AI agent (chat)" and
  workspace runs as "fixed scientific tool sequence (no language model)"; source link
  label "Request URL". Hydro water-limit explanation corrected in the system prompt.
- 10-question live test (DeepSeek deepseek-flash): 9/10 fully correct, 0/10 invented
  numbers. (1) Putrajaya 1 MWp: search -> assess, 238,568 m2, ~1,355 MWh, 52 s.
  (2) Hefei 5 MWp: search -> assess, target does not fit, no energy invented, 52 s.
  (3) Kuala Lumpur 2 MWp in Chinese: Chinese answer, target too large, 57 s.
  (4) list previous: 8 runs, 5 s. (5) energy of last assessment: right tools but took the
  oldest run (synthetic demo) and correctly declined to quote a number, 6 s -> cause fixed:
  list_assessments now states "newest first", gives latest_run_id, created_at and origin.
  (6) no place given: asked, no tool, 2 s. (7) Sirindhorn hydro: 0-2 % curtailment, 56 s.
  (8) dam with no data: asked for coordinates and MW, 2 s. (9) "Is this site approved?":
  clear No with five evidence gaps, 3 s. (10) "What is floating solar?": direct answer, 5 s.
- Consistency: the Putrajaya question asked three times gave identical tool choices and
  numbers (238,568 m2; 1.19 MWp; ~1,355 MWh), about 5 s each with cached data.
- Finding: Hefei search covered a small window near the city geocode and did not include
  Chao Lake (likely an OSM multipolygon relation, which the search omits).
- Research workspace walkthrough (live, 13 Dec 21:00): Putrajaya 1 MWp in manual mode gave
  the same result as chat (23.86 ha, limit 1.193 MWp, 1,354.6 MWh/yr) in about 8 s. The
  first map search failed with Overpass HTTP 502 and succeeded on retry. Fixes (checked
  live): candidates sorted largest first; clicking a lake on the map reports what was
  selected; busy-service errors show a highlighted box saying nothing was calculated and
  to retry in about 30 s; after applying map boundaries a note says no file is needed.
  Known limit unchanged: Putrajaya Lake itself (an OSM multipolygon relation) is not found.
- Chinese-language workspace run (live, 13 Dec 21:45): Chinese interface and the Chinese task
  "在杭州寻找适合 2 MWp 漂浮光伏项目的水体" parsed correctly (Hangzhou, Mode B, 2 MWp). Search in
  the default city-centre window: 82 water bodies; largest 27.62 ha (limit 1.381 MWp, so 2 MWp
  does not fit); with the target changed to 1 MWp: 1,104.5 MWh/yr, 4 s. A separate Hangzhou
  run (72.39 ha, 2 MWp): 2,165.3 MWh/yr, 1,083 kWh/kWp, vs ~1,355 kWh/kWp in Putrajaya.
  West Lake and the main Yuhang Nanhu body are not found (OSM multipolygon relations).
- Bug found and fixed during this run: the new workspace messages were English-only; they now
  follow the interface language (English/Chinese/Malay). The first version of that fix named
  its helper `L`, which hid the Leaflet map library and stopped the map from opening; renamed
  and re-tested live in Chinese and English (map, search, selection, no-file note, busy box).

## Economic scenario display (13 Dec 2026)

- Live workspace run with a user economic scenario (Putrajaya, 23.86 ha, 1 MWp, MYR; CAPEX 3,000/kWp,
  OPEX 40/kWp/yr, price 0.35/kWh, discount 8 %, 25 years, degradation 0.5 %/yr): LCOE 0.247 MYR/kWh,
  NPV 1,432,388 MYR, simple payback year 8, discounted payback year 11. An independent hand
  calculation agreed (difference ~0.01 %, from rounding of annual energy). A loss-making case
  (CAPEX 20,000/kWp) gives negative NPV and 'not recovered within lifetime', without errors.
- Problem found: the results page showed only one grey line (LCOE and NPV) and hid the paybacks,
  CAPEX, OPEX and revenue; the report printed raw JSON. Fixed: an economics card with all 8 values,
  units, and a plain verdict (NPV >= 0 is equivalent to LCOE <= price); the report now has a table.
  Display only; calculations unchanged. Checked live in English and Chinese.
- 4 new tests (tests/test_economics_report.py); full suite 67 Python tests and the 363-phrase
  i18n contract test pass.

## Annual-energy targets and version 0.4.5 (13 Dec 2026)

- Problem found in a user run: '帮我在河北石家庄附近找一个年发电量为3000万千瓦时发电量的湖泊' was not
  understood. The parser only read capacities, silently ran Mode A, and its pattern would have read
  'kWh' as 'kW'. The extracted place '河北石家庄附近' also geocoded to wrong places.
- Fixed: annual-energy targets (万/亿 千瓦时, 度电, kWh, MWh, GWh) are converted to a starting
  capacity with a disclosed planning yield of 1,100 kWh/kWp (project assumption, listed in Sources &
  methods); kWh is never read as kW; the workspace states the target it understood, or says none was
  found; suffixes such as 附近/周边/一带 are removed from place names. Version raised to 0.4.5 so the
  launcher never reuses an older background server. 8 new tests; full suite 75 tests pass.
- Live re-test (0.4.5): target understood as 30,000 MWh -> 27.273 MWp, Mode B; location 石家庄市.
  With the window on 黄壁庄水库 only a 4.14 ha pond was found: the reservoir is an OSM multipolygon
  relation and is skipped (known limitation; same as Putrajaya Lake and West Lake).
- Chat test 5 re-run: 'what was the annual energy in my last assessment' now uses the newest run
  (Shijiazhuang, 320.3 MWh). Pass.

## Multi-part lakes and reservoirs, version 0.4.6 (13 Dec 2026)

- Map search now also reads OpenStreetMap multipolygon relations (river-course relations excluded):
  member ways are joined into closed outlines, islands removed; incomplete rings are skipped, never
  guessed. A water body crossing the search box is kept whole (never clipped) and labelled. A closed
  way duplicating a relation is dropped. 4 new tests; full suite 79 tests pass.
- Live tests (0.4.6): Putrajaya Lake now found, 368.39 ha (the 23.86 ha lake is unchanged: 1.193 MWp).
  黄壁庄水库 (Huangbizhuang Reservoir) found, 4,329.71 ha; West Lake (Hangzhou) found, 597.18 ha.
- Full run of '帮我在河北石家庄附近找一个年发电量为3000万千瓦时发电量的湖泊' on Huangbizhuang Reservoir:
  target 30,000 MWh -> 27.273 MWp; modeled 36,111.7 MWh/yr (1,324 kWh/kWp), about 20 % above target
  because the 1,100 kWh/kWp planning yield is conservative (about 22.7 MWp would meet the target).
  Status 'needs review': the Chinese rules (水河湖〔2022〕216号) and drinking-water protection must be checked.
- The Overpass service returned HTTP 502 several times during testing; retrying after about 30 s worked.

## Code review and chat fixes, version 0.4.7 (14 Dec 2026)

- Full code review (84 tests, lint clean). Found and fixed: (1) chat assess_water used the small chat search
  window, so a reservoir crossing it (now returned since 0.4.6) got no energy; the window is now the water
  body's own outline, as in the workspace. (2) Chat could not take annual-energy targets; the model now passes
  the user's target text and code converts it (planning yield 1,100 kWh/kWp), so the model does no arithmetic.
  (3) Outdated statement about multipolygons in the model instructions. (4) Regional screening (Mode A) runs
  showed a meaningless target in chat. (5) Cloud-model errors were reported as 'local model not ready'.
  (6) One damaged saved file could break the history or conversation list. (7) Unused imports.
- UI: chat example questions and the model status line were English-only in Chinese/Malay mode; translated.
- Live tests (0.4.7, DeepSeek deepseek-flash): '在布城找能装 10 MWp 漂浮光伏的水体' -> Putrajaya Lake 3.68 km²,
  13,546 MWh/yr, 50 s. '在河北黄壁庄水库找一个能年发电 3000 万千瓦时的漂浮光伏水面' -> 27.27 MWp converted by
  the tool, 36,112 MWh/yr (identical to the workspace run), 53 s; one Overpass 502 retried automatically.

## Saved-assessment list, version 0.4.8 (14 Dec 2026)

- Each saved assessment now shows its origin (chat, workspace map selection, workspace area search, GeoJSON
  file, synthetic demo), local date and time, project size or regional screening, and the best modeled site
  with its capacity and annual energy; a filter box searches place and water-body names; up to 100 records.
  Damaged files are skipped. 4 new tests; full suite 88 tests pass.
- Live check (0.4.8, 20 saved runs): all 20 listed with correct numbers; filter 'Putrajaya' 10/20,
  '黄壁庄' 2/20, 'xyz' 0/20 with a message; clicking a record opens its result page; Chinese and English
  labels correct. Place names are matched as stored (Malaysian places in English, e.g. 'Putrajaya', not '布城').

## Competition-rules check, version 0.4.9 (14 Dec 2026)

- Checked the slides and package against the handbook rules and evaluation criteria.
- Fresh-computer start: the launcher stopped with 'Local model files missing' even when a cloud key was
  present, and Start Agent.cmd never installed the desktop-window library. Fixed: the local model is
  optional at start-up, and the launcher opens the app in the browser when the desktop library is absent.
  A fresh unzip of the package served the app, history and model status correctly in browser mode.
- The no-model message now says how to add a DeepSeek key or the local model, and that the research
  workspace works without one. SUBMISSION-README gained step-by-step run instructions; the README
  no longer says the first visit defaults to Chinese (it defaults to English).

## User test by a classmate, version 0.5.0 (14 Dec 2026)

- A classmate tested the package independently (Harbin, Hangzhou, a Mac) and reported 7 issues:
  (1) HTTPS failed on macOS python.org Python (no certificates); (2) no ice/snow warning for Harbin;
  (3) an unnamed, unknown-type water body was selected; (4) Harbin missing from the built-in place list;
  (5) West Lake (a protected World Heritage landscape) ranked first; (6) search only near the city centre;
  (7) Overpass HTTP 502 was retried only once.
- Fixed: (1) certifi certificates for all HTTPS calls; (2) months with mean air temperature below 0 C are
  flagged with their energy share, not derated; (3) unnamed/unknown water is marked for a satellite check;
  (5) water bodies mostly (>= 50 %) inside OSM-mapped protected areas, national parks, nature reserves or
  heritage relations are excluded and named; (7) up to 2 attempts on the main server plus 2 mirrors, and
  an unreadable (HTML) reply is treated as a failed attempt. Noted as limitations: (4) and (6).
- Live tests (0.5.0): ice flag on a drawn Harbin test polygon with NASA POWER 2023 weather: 5 months
  (Jan -19.1, Feb -12.2, Mar ~0, Nov -10.3, Dec -20.2 C), 42.5 MWh = 33 % of annual energy, shown in the
  results page. During testing every public Overpass server was down (main: HTTP 502 'at capacity';
  kumi, private.coffee: database error; mail.ru: 504), so the West Lake protected-area test is pending
  until the service recovers; the program reported the outage and calculated nothing.
- 97 automated tests pass (9 new for these fixes).

## API keys, Claude, target guard, downloads and readable reports, version 0.5.0 (15 Dec 2026)

- API key box in the chat sidebar: a DeepSeek or Claude key is saved to cloud-api-key.txt on this computer
  (8-200 safe characters; empty removes it; refused while a conversation is running). Keys starting with
  sk-ant- use Anthropic Claude (claude-sonnet-5-5, Messages API); other keys use DeepSeek. Claude path tested
  with mocked replies (4 tests); live use depends on the user's key.
- Target guard: for a vague question the agent once assumed 5 MWp. search_waters and assess_water now refuse a
  capacity or energy target that does not appear in the user's own messages, so the model must ask (3 tests).
- Download buttons did nothing in the desktop window (pywebview blocks downloads by default); enabled, so report,
  CSV, JSON and hourly files open a Save dialog.
- Report readability: chat runs name the OpenStreetMap boundary chosen by the agent; JSON blocks replaced with
  tables; numbers rounded; one site table plus a monthly energy table; terms explained; hourly CSV gains local
  time (Malaysia/China UTC+8) beside UTC; site CSV uses plain column names and units. Checked against a real run
  (Sungai Labu ORS): hourly sum 1,354.1 MWh equals the annual energy; no negative values; peak below AC rating.
- The Report button now downloads the report as a standalone HTML page (opens in any browser; print to PDF);
  the Markdown original stays in the run folder. 110 automated tests pass; 404 interface phrases checked.
- Desktop window: download buttons hand the file to the default web browser (the embedded browser ignores
  download links); files get readable names (type, water body, date, run id). The outdated "MAP WORKFLOW · 0.3"
  badge is removed; the results subtitle reads "Fixed project size · From the AI chat" instead of "Mode B · IMPORT".
- Fresh unzip of the submission package: server starts, /api/config, chat model status, report download
  (HTML, named file) all respond; 110 tests pass from the unzipped copy.

## Claude option removed, version 0.5.0 (16 Dec 2026)

- The Anthropic Claude option was removed: a live test with a Claude key did not work, so the chat now uses
  DeepSeek only (or the optional local model). Interface texts, documentation and slides were updated; the four
  Claude provider tests were removed. 106 automated tests pass; 404 interface phrases checked.
