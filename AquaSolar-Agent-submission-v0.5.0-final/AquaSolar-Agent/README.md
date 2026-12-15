# AquaSolar Agent 0.5.0

AI research agent for early-stage floating solar screening on lakes and reservoirs.
Start it with **AquaSolar.exe** (demo laptop) or `Start Agent.cmd`; see SUBMISSION-README.md.

- **Chat**: needs a language model. Click **API key** at the bottom of the chat sidebar and save a
  DeepSeek key (`deepseek-flash`) or a Claude key starting with `sk-ant-` (`claude-sonnet-5-5`).
  The key is stored only in `cloud-api-key.txt` in this folder; never share or package it.
  Without a key, the optional local Qwen3 4B model (LOCAL-SETUP.txt) is used if installed.
- **Research workspace**: needs no model; map selection, assumptions, optional economics, results.
- The agent chooses among six allowlisted tools; pvlib and PyProj do every calculation.
  Downloads: report as a web page (opens in any browser; Ctrl+P saves it as PDF), site table (CSV), audit file (JSON) and 8,760 hourly values
  with local time and UTC.

The sections below are earlier development notes (from version 0.3); where they differ, the
text above and SUBMISSION-README.md are current.

# AquaSolar AI local prototype

Version 0.3. A local research agent for preliminary floating photovoltaic assessment in China and Malaysia. No slides are included. No service is published and no paid model is configured.

## Interface languages

Use the clearly labeled **中文 / English / Bahasa Melayu** buttons in the top header. The first visit defaults to English; the selected language is remembered in this browser. Switching does not reload the page, reset inputs, cancel a run or change scientific results. Form labels, assumptions, results, statuses and common activity messages are translated. Reference titles, original technical diagnostics, model-generated prose, raw JSON and downloadable audit reports retain their original language. The report download explicitly identifies the English original.

Translations are in `web/translations.json`; behavior is in `web/i18n.js` and application code in `web/app.core.js` and `web/workflow.js`. Run `python build_ui.py` after editing these source files to rebuild the dependency-free `web/app.js` bundle. Run `node tests/test_i18n.cjs` to check the language-switching contract. No translation service receives any data.

## Start on this Windows computer

Double-click **Start Agent.cmd**. Keep its terminal open while using the application. Your browser opens at `http://127.0.0.1:8765`. Close the terminal or press Ctrl+C to stop the application.

The launcher creates an isolated `.venv`. If the delivered `wheels` directory is present, dependencies install offline from its pinned wheel set. Otherwise a Python package download is necessary. It first uses this computer's Codex-managed Python if available, or a system Python installation; Python 3.12 is recommended. The application is not a standalone executable and the base Python installation must remain available.

If port 8765 is already occupied, run `.venv\Scripts\python.exe app.py --port 8766 --open`. Do not bind this prototype to a public network. No account or authentication system for multiuser hosting is implemented.

## First run

1. Choose **Try synthetic demo**. It selects an offline dataset with explicitly invented water polygons and weather, but does not automatically accept assumptions.
2. Review the scenario parameters and tick the acknowledgment, then click **Run assessment**.
3. Inspect the activity log, candidate table, map and monthly modeled energy. Download the report, site CSV, complete JSON audit and hourly modeled output.
4. For real research, select **Public OSM discovery** and enter a small study window, or import your own licensed GeoJSON. Internet access is required for public sources.

The initial Putrajaya window and alternate Hefei window are coordinate examples, not approved project sites or administrative boundary datasets. The country selector is a coarse geographic sanity check, not an authoritative jurisdiction service. Natural-language region names do not silently move the study window; the visible bounds control the query.

## Implemented capabilities

- Mode A regional scenario capacity and Mode B fixed MWp screening. Automatic mode recognizes MW/MWp/兆瓦 requests; structured inputs remain available.
- An adaptive tool orchestrator: plans steps, discovers data, applies hard gates, selects detailed candidates, changes weather provider on retrieval failure, continues after site-specific failures, and returns partial data-gap reports when required.
- Optional **local Ollama** planning via `127.0.0.1:11434`. Choose an already installed model. It can propose a narrative plan; it cannot alter scientific parameters or bypass screening. No model is downloaded automatically. Without a local model this is a structured, rule-based research agent, not an LLM reasoning system.
- OSM/Overpass bounded water-polygon discovery, GeoJSON import, WGS84 ellipsoidal area with PyProj, duplicate/overlap checks and geometry validation.
- Explicit scenario assumptions for eligible area, footprint coverage and density; no hidden adoption of literature thresholds.
- Complete-year hourly NASA POWER weather with a PVGIS 5.3 ERA5 fallback; pvlib irradiance decomposition/transposition, Faiman temperature and PVWatts DC/inverter model.
- A transparent single-objective investigation ordering, not an implemented six-dimensional GIS-MCDA system.
- Optional user-input unlevered pre-tax LCOE, NPV, revenue and payback scenarios; no invented costs or tariffs.
- Crossref literature metadata search, curated method references, provenance hashes, cache, bounded retries, cancellation and local run history.
- A 20-section preliminary report with unavailable modules explicitly identified.

## Scientific interpretation

`scenario capacity = eligible/scenario area (m²) × footprint coverage × density (Wp/m²) / 1,000,000`.

When eligible area is unknown, a visible **assumed eligible fraction** is used only for exploration. It is not a stable-water estimate or legal eligibility result. Coverage is a fraction of eligible/scenario area, not automatically total lake area. Density is per installation footprint and includes the chosen spacing convention.

PV outputs are simulated pre-grid AC energy, not measured performance or guaranteed export. Faiman coefficients, wind-height proxy, optical simplification, system losses and technology parameters are acknowledged scenarios. No extra FPV cooling gain is added. POWER GHI uses Erbs decomposition and isotropic transposition; PVGIS fallback supplies tilted-plane radiation. Source differences are disclosed. Full-year consistency and missing values are checked; absent data is not filled.

The initial illustrative settings are not scientific recommendations. Zero forecast uncertainty is not claimed. Coverage-only sensitivity is not a calibrated probabilistic uncertainty analysis. Imported `clear` statuses are user declarations with evidence, not independent verification.

Known prohibitions exclude sites before ordering. Unknown legal/environmental/engineering/grid conditions remain `needs_review`. The “investigation priority” list may contain unresolved sites and is never called a construction shortlist. The prototype always returns no construction approvals. In Mode B only successfully modeled candidates receive an energy-based investigation order, and the detailed assessment budget limits that comparison.

## Data coverage and limitations

OSM discovery currently reads **closed ways only**. It omits multipolygon relations, unmapped waters and incomplete/open ways. It is not an exhaustive lake database. No automatic HydroLAKES download, stable-water raster processing, real grid headroom, bathymetry, protected-area overlay, local regulatory validation or real hydro dispatch retrieval is implemented. Cross-window waters are displayed but excluded from investigation totals; the displayed full-water area is not counted as regional potential.

China requires local review of applicable water-management restrictions. Malaysian approvals also require local evidence. The tool does not establish permits or engineering safety. Hydro-solar dispatch has a tested accounting function but no UI workflow without actual aligned inputs. IRR, emissions accounting, full MCDA, optimal dispatch and engineering design remain future work.

## GeoJSON contract

Use a WGS84 `FeatureCollection` with valid Polygon/MultiPolygon geometries, up to 300 features and 4 MB. Every feature needs `properties.id`, `source` and `license`; `name`, `water_type` and `data_class` are recommended. See `examples/import-template.geojson` for a geometry-free template; no fictional measured site is supplied.

Optional properties: `eligible_area_m2`, `eligibility_evidence`, `legal_status`, `environmental_status`, `engineering_status`, `grid_status`, and `china_rule_review` for Chinese local rule evidence. Status values are `clear`, `unknown` or `prohibited`; missing status means unknown. Eligible area must not exceed computed total area and must have an evidence description. References should identify the source, date and scope of the claim. Do not submit personal/confidential data.

## Sources and licenses

- OpenStreetMap contributors, ODbL 1.0: https://www.openstreetmap.org/copyright . OSM-derived extracts retain attribution and applicable database rights.
- NASA POWER hourly documentation: https://power.larc.nasa.gov/docs/services/api/temporal/hourly/ . Retain provider metadata, units and acknowledgment.
- JRC PVGIS documentation: https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en . The adapter pins v5.3; future changes must be explicit.
- Crossref REST metadata: https://www.crossref.org/documentation/retrieve-metadata/rest-api/ . Metadata retrieval is not full-text review or retraction clearance.
- Holmgren, W. F., Hansen, C. W., & Mikofski, M. A. (2018). pvlib python. Journal of Open Source Software, 3(29), 884. https://doi.org/10.21105/joss.00884
- World Bank Group et al. (2019). Where Sun Meets Water: Floating Solar Handbook for Practitioners. https://documents.worldbank.org/en/publication/documents-reports/documentdetail/418961572293438109
- Selj et al. (2025). Floating photovoltaic power plants: A review of energy yield, reliability, and maintenance. IEA PVPS T13-31:2025. https://iea-pvps.org/wp-content/uploads/2025/04/IEA-PVPS-T13-31-2025-REPORT-Floating-PV-Plants.pdf

No source text grants software execution permissions. No copied academic full text or restricted datasets are bundled. Code publication/license selection remains the owner's decision; third-party dependencies retain their licenses. This prototype was developed with Codex assistance and must be disclosed accordingly in competition materials.

## Testing and storage

Run `python -m unittest discover -s tests -v` from the project directory with the project environment. Test fixtures are synthetic and do not constitute independent field validation. See `VALIDATION.md` for tests actually executed and live-source observations.

`data/cache/` contains seven-day provider caches, `data/runs/<id>/` stores reports/results/hourly exports, and `data/logs/` stores failure diagnostics. Cached weather preserves retrieval time and payload hash. Full request configuration and tool events travel with each completed result. Keep these directories out of a future public repository until rights and data sensitivity are reviewed.

The server binds loopback only, restricts request size, validates a per-session CSRF token and rejects foreign Host headers. User strings are escaped in the UI and spreadsheet-formula prefixes are neutralized in CSV text fields. These controls do not make it suitable for public hosting.

## Request-to-map workflow (version 0.3)

1. Describe a region and optional explicit capacity in the new request panel. Example: `Find water bodies in Putrajaya for a 0.1 MWp floating solar project`. Chinese/Malay patterns and common aliases are supported. Use the location override for an unrecognized place. This is a bounded rule parser, not an LLM; arbitrary engineering/legal conditions are not interpreted. Conflicting capacity numbers are rejected.
2. Select the correct location result. Searches are explicit, cached and serialized, with no autocomplete. Geocoder boxes are navigation aids, never lake boundaries. Large regions are examined in small map windows; administrative containment is not verified.
3. Adjust the OSM map and search water bodies. Closed-way polygons, geodesic areas and capacity previews appear. Open, invalid or cross-window boundaries are omitted. Relations remain outside discovery coverage. If over 300 features return, zoom in. No exhaustive inventory is claimed.
4. Select candidates or draw a missing boundary. Click vertices, undo mistakes, provide a name and evidence note, and finish to measure. Drawing supports one exterior ring; import GeoJSON for islands, holes or multipolygons. The basemap is OSM cartography, not satellite imagery. Drawn outlines are unverified estimates. Do not trace invisible shorelines.
5. Confirm geometry, apply polygons, review scenario assumptions and run the existing hourly model. Geometry confirmation does not establish permits, ecology, engineering or grid suitability. Workflow and boundary provenance are included in JSON and the report appendix.
6. Read Preliminary conclusions: area-based capacity limit, capacity used in the energy model, modeled energy and missing evidence are distinct. A target above the current area scenario receives no hourly simulation or energy priority.

Google Maps buttons open external searches. This version does not call paid Google APIs, scrape Google Maps, process Google imagery or derive boundaries from Google. It implements the no-key public-map workflow selected by the user. Real weather and open map providers require internet access.

The local map library is Leaflet 1.9.4; its BSD-2-Clause license is bundled in web/vendor/Leaflet-LICENSE.txt. Visible OSM attribution is retained. Browser tiles load only for the viewed area and use normal HTTP caching, without bulk prefetch. Sources: https://leafletjs.com/reference-1.9.4.html ; https://operations.osmfoundation.org/policies/nominatim/ ; https://operations.osmfoundation.org/policies/tiles/ .
