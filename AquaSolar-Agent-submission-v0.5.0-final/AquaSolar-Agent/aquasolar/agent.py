"""An adaptive, auditable tool agent with an optional local Ollama planner."""
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import box, mapping, shape

from .providers import PublicClient
from .science import area_m2, capacity, economics, ice_risk, number, simulate_pv

BASELINE = {"coverage": 0.1, "density": 100, "eligible_fraction": 0.5,
    "tilt": 10, "azimuth": 180, "albedo": 0.06, "u0": 25, "u1": 6.84,
    "gamma": -0.004, "loss_pct": 14, "dc_ac": 1.2, "inverter_eff": 0.96}
BOUNDS = {"coverage": (0.001, 1), "density": (1, 500), "eligible_fraction": (0.001, 1),
    "tilt": (0, 60), "azimuth": (0, 360), "albedo": (0, 1), "u0": (1, 100),
    "u1": (0, 30), "gamma": (-0.02, 0), "loss_pct": (0, 80), "dc_ac": (1, 3), "inverter_eff": (0.5, 1)}
REFERENCES = [
    {"title": "World Bank et al. (2019). Where Sun Meets Water: Floating Solar Handbook for Practitioners", "url": "https://documents.worldbank.org/en/publication/documents-reports/documentdetail/418961572293438109", "reading_level": "Phase 0 selected sections reviewed"},
    {"title": "Holmgren, Hansen & Mikofski (2018). pvlib python", "url": "https://doi.org/10.21105/joss.00884", "reading_level": "Software method reference"},
    {"title": "IEA PVPS (2025). Floating PV Power Plants: Energy Yield, Reliability and Maintenance", "url": "https://iea-pvps.org/wp-content/uploads/2025/04/IEA-PVPS-T13-31-2025-REPORT-Floating-PV-Plants.pdf", "reading_level": "Phase 0 thermal-model sections reviewed"},
    {"title": "NASA POWER hourly API documentation", "url": "https://power.larc.nasa.gov/docs/services/api/temporal/hourly/", "reading_level": "Provider documentation"},
    {"title": "PVGIS non-interactive API documentation", "url": "https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en", "reading_level": "Provider documentation"},
]


def validate_request(raw: dict) -> dict:
    country = raw.get("country", "Malaysia")
    if country not in ("China", "Malaysia"):
        raise ValueError("Select China or Malaysia")
    mode = raw.get("mode", "A")
    if mode not in ("A", "B", "auto"):
        raise ValueError("Unknown operation mode")
    prompt = str(raw.get("prompt", ""))[:2000]
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:MWp?|兆瓦)", prompt, re.I)
    if mode == "auto":
        mode = "B" if match else "A"
    target_value = match.group(1) if raw.get("mode") == "auto" and match else raw.get("target_mwp") or (match.group(1) if match else 50)
    target = number(target_value, "target MWp", 0.001, 10000)
    origin = raw.get("source", "live")
    if origin not in ("live", "demo", "import"):
        raise ValueError("Unknown data source")
    if not raw.get("accept_assumptions"):
        raise ValueError("Review and accept the labeled scenario assumptions before running")
    bbox = raw.get("bbox", [2.85, 101.6, 3.05, 101.8])
    if not isinstance(bbox, list) or len(bbox) != 4:
        raise ValueError("Study window must be [south, west, north, east]")
    bbox = [number(v, "coordinate", -180, 180) for v in bbox]
    s, w, n, e = bbox
    if not (-85 <= s < n <= 85 and -180 <= w < e <= 180) or n - s > 1 or e - w > 1:
        raise ValueError("Choose an ordered study window no larger than 1 degree on each side")
    # Coarse jurisdiction sanity check only; not an administrative boundary test.
    if country == "Malaysia" and not (-1 <= s < n <= 9 and 98 <= w < e <= 120):
        raise ValueError("Study window is outside the prototype's Malaysia envelope")
    if country == "China" and not (18 <= s < n <= 54 and 73 <= w < e <= 135):
        raise ValueError("Study window is outside the prototype's China envelope")
    assumptions = {k: number(raw.get("assumptions", {}).get(k, v), k, *BOUNDS[k]) for k, v in BASELINE.items()}
    economics_input = raw.get("economics") or None
    map_context=raw.get('map_context')
    if map_context is not None:
        if origin!='import' or not isinstance(map_context,dict) or map_context.get('boundaries_confirmed') is not True:
            raise ValueError('Confirm map boundaries before running')
        if len(json.dumps(map_context))>30000:raise ValueError('Map context is too large')
    if economics_input:
        if economics_input.get("currency") not in ("MYR", "CNY", "USD"):
            raise ValueError("Economic currency must be MYR, CNY or USD")
        economics(1, 1000, economics_input)  # Validate the contract before launching work.
    return {"country": country, "mode": mode, "target_mwp": target, "prompt": prompt,
        "source": origin, "bbox": bbox, "region": str(raw.get("region", "Custom study window"))[:120],
        "year": int(number(raw.get("year", 2023), "weather year", 2005, 2023)),
        "detail_limit": int(number(raw.get("detail_limit", 3), "detailed candidates", 1, 6)),
        "assumptions": assumptions, "economics": economics_input, "geojson": raw.get("geojson"),
        "map_context":map_context,
        "planner": "ollama" if raw.get("planner") == "ollama" else "structured",
        "ollama_model": str(raw.get("ollama_model", "qwen3:8b"))[:100]}


def demo_features(bbox: list) -> list:
    s, w, n, e = bbox
    features = []
    sizes = [0.06, 0.08, 0.1, 0.13, 0.16, 0.19, 0.22]
    for i, factor in enumerate(sizes):
        x = w + (e - w) * (0.08 + (i % 3) * 0.3)
        y = s + (n - s) * (0.08 + (i // 3) * 0.3)
        g = mapping(box(x, y, x + (e-w)*factor, y + (n-s)*factor))
        props = {"id": f"synthetic-{i+1}", "name": f"Synthetic water {chr(65+i)}", "water_type": "reservoir" if i % 2 else "pond",
            "source": "Synthetic test fixture; no real site", "license": "Project-generated synthetic fixture", "data_class": "Simulated Data",
            "legal_status": "prohibited" if i == 3 else "clear", "environmental_status": "clear", "engineering_status": "clear", "grid_status": "clear",
            "eligibility_evidence": "Synthetic scenario only", "eligible_area_m2": area_m2(g)*0.6}
        if i == 1:
            props["grid_status"] = "unknown"
        features.append({"type": "Feature", "geometry": g, "properties": props})
    return features


def synthetic_weather(lat: float, lon: float, year: int) -> pd.DataFrame:
    import pvlib
    index = pd.date_range(f"{year}-01-01", f"{year+1}-01-01", freq="h", inclusive="left", tz="UTC")
    clear = pvlib.location.Location(lat, lon).get_clearsky(index)
    # Fixed invented cloud multiplier: fixture only, not observed/reanalysis weather.
    return pd.DataFrame({"ghi": clear.ghi*0.65, "temp_air": np.full(len(index), 27.0),
                         "wind_speed": np.full(len(index), 2.0)}, index=index)


def local_plan(config: dict) -> str:
    """Local model may propose a plan but cannot alter data, numerical assumptions or gates."""
    messages = [{"role": "system", "content": "You are a research planner. Write a concise English FPV research plan. Do not invent results, parameters, data access or approvals. Numeric calculations are performed by separate tools. The study window and mode are fixed by the user."},
                {"role": "user", "content": json.dumps({k: config[k] for k in ("country", "mode", "target_mwp", "region", "prompt")})}]
    request = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps({"model": config["ollama_model"], "messages": messages, "stream": False}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=45) as response:
        result = json.loads(response.read(1024*1024))
    return str(result["message"]["content"])[:6000]


class Agent:
    def __init__(self, root: Path, log, cancelled=lambda: False, client=None):
        self.root, self.log, self.cancelled = root, log, cancelled
        self.client = client or PublicClient(root / "cache")

    def checkpoint(self):
        if self.cancelled():
            raise InterruptedError("Run cancelled by user")

    def run(self, config: dict, run_id: str) -> dict:
        self.checkpoint()
        self.log("Plan", f"Mode {config['mode']}: assess {config['region']}; inspect constraints before ranking", "running")
        result = {"id": run_id, "created_at": datetime.now(timezone.utc).isoformat(),
            "version": "0.1.0", "config": {k:v for k,v in config.items() if k != "geojson"}, "sources": [],
            "references": list(REFERENCES), "sites": [], "warnings": [], "planner": "Research workspace: fixed scientific tool sequence (no language model)",
            "scope": ("Study window fitted to the water bodies selected on the map; not an administrative boundary." if config.get("map_context")
                      else "User-selected rectangular study window, not a verified administrative boundary."),
            "ranking_method": "Transparent single-objective investigation priority: scenario capacity in Mode A; modeled specific yield in Mode B. Not six-dimension GIS-MCDA.",
            "limitations": ["Desktop screening only; no construction approval or investment recommendation.",
                "No stable-water raster, local restriction layer, bathymetry or grid-headroom verification is built in.",
                "Unverified eligible area uses a separately labeled scenario fraction, never a measured value.",
                "No calibrated FPV cooling gain; no automatic hydro dispatch or engineering certification.",
                "Weather is a coarse satellite/reanalysis grid (NASA POWER), not a local station; wind at 10 m height stands in for wind at the panels; module heat-loss and optical-loss values are assumed.",
                "Model output is pre-grid AC energy. Unknown grid capacity means deliverable energy is unknown."]}
        if config["planner"] == "ollama":
            try:
                result["local_model_plan"] = local_plan(config)
                result["planner"] = "Local Ollama plan + constrained adaptive scientific tools"
                self.log("Local planner", "Local model plan received; numerical and eligibility gates remain deterministic", "success")
            except Exception:
                result["warnings"].append("Local Ollama unavailable; used structured tool planner. No remote or paid model called.")
                self.log("Replan", "Local LLM unavailable; continue with structured planning", "warning")
        if config["source"] == "demo":
            features = demo_features(config["bbox"])
            result["warnings"].append("SYNTHETIC DEMO: every water body and weather series is invented for testing; no real-site recommendation.")
            result["sources"].append({"name": "Synthetic demonstration", "license": "Project-generated", "data_class": "Simulated Data"})
        elif config["source"] == "import":
            geo = config.get("geojson")
            if not isinstance(geo, dict) or geo.get("type") != "FeatureCollection" or not isinstance(geo.get("features"), list):
                raise ValueError("Import a GeoJSON FeatureCollection")
            features = geo["features"]
            if len(features) > 300:
                raise ValueError("Import is limited to 300 features")
            result["sources"].append({"name": "Water boundaries selected on the map" if config.get("map_context") else "User GeoJSON", "sha256": hashlib.sha256(json.dumps(geo, sort_keys=True).encode()).hexdigest(),
                                     "license": "Per-feature declared license; not independently verified"})
        else:
            self.log("Discover water", "Querying OSM closed water polygons in the selected study window", "running")
            try:
                features, source = self.client.waterbodies(config["bbox"])
                result["sources"].append(source)
            except Exception as exc:
                features = []
                result["warnings"].append(f"Water discovery failed: {exc}. Import licensed GeoJSON or retry a smaller window.")
                self.log("Replan", "Water source failed; stop dependent site calculations and return a data-gap report", "warning")
        self.checkpoint()
        if config["country"] == "China":
            result["warnings"].append("China: local applicability of 水河湖〔2022〕216号 and subsequent rules requires review before any eligibility claim.")
        self.log("Screen", f"Inspecting {len(features)} source features; unknown constraints remain unresolved", "running")
        seen, shapes = set(), []
        s,w,n,e = config["bbox"]
        window = box(w,s,e,n)
        for feature in features:
            self.checkpoint()
            props = feature.get("properties") or {}
            fid = str(props.get("id", ""))
            if not fid or fid in seen:
                result["warnings"].append("Skipped missing or duplicate feature ID")
                continue
            seen.add(fid)
            try:
                geom = shape(feature["geometry"])
                area = area_m2(feature["geometry"])
                if not geom.intersects(window):
                    continue
                if not props.get("source") or not props.get("license"):
                    raise ValueError("Each feature requires source and license")
                overlap = any(geom.intersection(other).area / min(geom.area, other.area) > 0.8 for other in shapes)
                shapes.append(geom)
                fully_inside = window.covers(geom)
                eligible = props.get("eligible_area_m2")
                if eligible is not None:
                    eligible = number(eligible, "eligible area", 0, area)
                    if not props.get("eligibility_evidence"):
                        raise ValueError("Declared eligible area requires eligibility_evidence")
                scenario_area = eligible if eligible is not None else area * config["assumptions"]["eligible_fraction"]
                cap = capacity(scenario_area, config["assumptions"]["coverage"], config["assumptions"]["density"])
                status, reasons = "desktop_eligible", []
                gates = [props.get(k, "unknown") for k in ("legal_status", "environmental_status", "engineering_status", "grid_status")]
                protected = props.get("protected_area")
                if protected:
                    status, reasons = "excluded", [f"Inside a mapped {protected.get('kind', 'protected area')} ({protected.get('name', 'unnamed')}); "
                                                   "excluded unless the managing authority confirms floating solar is allowed"]
                elif "prohibited" in gates:
                    status, reasons = "excluded", ["Declared prohibited constraint; cannot be offset by capacity or energy"]
                elif not all(x == "clear" for x in gates) or eligible is None or not props.get("eligibility_evidence"):
                    status, reasons = "needs_review", ["Critical permission, environmental, engineering, grid or eligible-area evidence missing"]
                if not fully_inside:
                    status = "needs_review" if status != "excluded" else status
                    reasons.append("Waterbody crosses study window; full area displayed, not included in regional totals")
                if overlap:
                    status = "needs_review" if status != "excluded" else status
                    reasons.append("Potential duplicate overlapping waterbody; identity must be resolved")
                if config["country"] == "China" and not props.get("china_rule_review") and status != "excluded":
                    status = "needs_review"
                    reasons.append("Chinese local regulatory applicability not documented")
                if config["mode"] == "B" and cap < config["target_mwp"]:
                    if eligible is not None:
                        status = "excluded"
                        reasons.append("Insufficient declared eligible area under the selected layout scenario")
                    else:
                        status = "needs_review" if status != "excluded" else status
                        reasons.append("Target exceeds this assumed-area scenario; actual capacity not established")
                if str(props.get("name", "")).startswith("Unnamed water") and props.get("water_type", "unknown") == "unknown":
                    reasons.append("Name and type are not recorded in OpenStreetMap; confirm on satellite imagery that this is open, permanent water")
                point = geom.representative_point()
                site = {"id": fid, "name": str(props.get("name") or fid), "water_type": str(props.get("water_type", "unknown")),
                    "protected_area": props.get("protected_area"), "protected_check": props.get("protected_check"),
                    "geometry": feature["geometry"], "lat": point.y, "lon": point.x, "area_m2": area,
                    "eligible_area_m2": eligible, "scenario_base_area_m2": scenario_area,
                    "area_basis": "Declared eligible area" if eligible is not None else "Assumed eligible fraction of total mapped area",
                    "scenario_capacity_mwp": cap, "project_mwp": config["target_mwp"] if config["mode"] == "B" else cap,
                    "status": status, "reasons": reasons, "source": props["source"], "license": props["license"],
                    "evidence": props.get("eligibility_evidence"), "data_class": props.get("data_class", "Estimated Data"),
                    "boundary_record": props.get('boundary_record'),
                    "solar": None, "economics": None, "inside_window": fully_inside, "duplicate_suspected": overlap}
                result["sites"].append(site)
            except (ValueError, KeyError, TypeError) as exc:
                result["warnings"].append(f"Skipped feature {fid}: {exc}")
        candidates = sorted([x for x in result["sites"] if x["status"] != "excluded" and x["inside_window"] and not x["duplicate_suspected"] and x["project_mwp"] > 0 and (config['mode']!='B' or x['scenario_capacity_mwp']>=config['target_mwp'])],
                            key=lambda x: (x["status"] == "desktop_eligible", x["scenario_capacity_mwp"]), reverse=True)
        result["detail_selection"] = "Up to selected budget, prioritizing declared desktop-eligible sites, then scenario capacity; no global optimality claim."
        result["detailed_site_ids"] = []
        folder = self.root / "runs" / run_id
        folder.mkdir(parents=True, exist_ok=True)
        for site in candidates[:config["detail_limit"]]:
            self.checkpoint()
            self.log("Solar analysis", f"{site['name']}: hourly PV simulation at {site['project_mwp']:.3f} MWp", "running")
            try:
                if config["source"] == "demo":
                    weather = synthetic_weather(site["lat"], site["lon"], config["year"])
                    source = {"name": "Synthetic clear-sky x 0.65; constant 27 C and 2 m/s", "data_class": "Simulated Data"}
                else:
                    weather, source = self.client.weather(site["lat"], site["lon"], config["year"], config["assumptions"], self.log)
                self.checkpoint()
                solar, power = simulate_pv(weather, site["lat"], site["lon"], site["project_mwp"], config["assumptions"], config["year"])
                site["solar"] = solar
                site["ice_risk"] = ice_risk(weather["temp_air"], power)
                if site["ice_risk"]:
                    ir = site["ice_risk"]
                    site["reasons"].append(f"Ice and snow risk: {len(ir['freezing_months'])} months with mean air temperature below 0 C "
                                           f"(months {', '.join(map(str, ir['freezing_months']))}); {ir['energy_mwh']:,.1f} MWh "
                                           f"({ir['share']:.0%}) modeled in them is not reduced for ice or snow")
                    if site["status"] == "desktop_eligible":
                        site["status"] = "needs_review"
                source["site_id"] = site["id"]
                result["sources"].append(source)
                result["detailed_site_ids"].append(site["id"])
                filename = hashlib.sha256(site["id"].encode()).hexdigest()[:12] + "-hourly.csv"
                local = power.index.tz_convert(LOCAL_TZ.get(config["country"], "UTC"))
                pd.DataFrame({"local_time": local.strftime("%Y-%m-%d %H:%M %z"), "timestamp_utc": power.index.strftime("%Y-%m-%d %H:%M"),
                              "ac_power_kw": power.round(3).to_numpy()}).to_csv(folder / filename, index=False)
                site["hourly_file"] = filename
                if config["economics"]:
                    site["economics"] = economics(site["project_mwp"], solar["annual_mwh"], config["economics"])
                self.log("Solar analysis", f"{site['name']}: complete {solar['hours']}-hour scenario validated", "success")
            except Exception as exc:
                site["reasons"].append(f"Solar assessment unavailable: {exc}")
                self.log("Replan", f"{site['name']}: energy unavailable; retain evidence gap and continue next candidate", "warning")
        self.checkpoint()
        if config["source"] != "demo":
            self.log("Literature", "Searching Crossref metadata; no automatic parameter adoption", "running")
            try:
                papers, source = self.client.literature(f"floating photovoltaic {config['country']} site selection")
                result["discovered_literature"] = papers
                result["sources"].append(source)
            except Exception as exc:
                result["warnings"].append(f"Literature search unavailable: {exc}; curated references retained")
        if config["mode"] == "A":
            ordered = sorted(candidates, key=lambda x: x["scenario_capacity_mwp"], reverse=True)
        else:
            ordered = sorted([x for x in candidates if x["solar"]], key=lambda x: x["solar"]["specific_yield_kwh_kwp"], reverse=True)
        result["investigation_priority_ids"] = [x["id"] for x in ordered[:6]]
        result["desktop_shortlist_ids"] = [x["id"] for x in ordered if x["status"] == "desktop_eligible"][:6] if config["source"] != "demo" else []
        result["construction_recommendations"] = []
        if any(x.get("ice_risk") for x in result["sites"]):
            result["limitations"].insert(0, "Ice and snow are not modeled: months with mean air temperature below 0 C are flagged per site, and their energy is not reduced.")
        checks = {x.get("protected_check") for x in result["sites"]}
        if "unavailable" in checks:
            result["limitations"].insert(0, "The protected-area check was unavailable for this run; protected status of the water bodies is unknown.")
        elif checks & {"inside", "clear_of_mapped_areas"}:
            result["limitations"].append("Protected areas: only areas mapped in OpenStreetMap (protected areas, national parks, nature reserves, heritage relations) were checked; drinking-water protection zones are rarely mapped.")
        result['conclusions']=[]
        for site in result['sites']:
            fit=None if config['mode']=='A' else site['scenario_capacity_mwp']>=config['target_mwp']
            if site.get('protected_area'): outcome='Excluded: inside a mapped protected or heritage area'
            elif site['status']=='excluded': outcome='Excluded by declared constraints'
            elif fit is False: outcome='Target exceeds the current area scenario'
            elif not site['inside_window'] or site['duplicate_suspected']:outcome='Boundary or identity review required'
            elif not site['solar']:outcome='Energy assessment incomplete'
            else:outcome='Further investigation only; suitability is unverified'
            result['conclusions'].append({'site_id':site['id'],'name':site['name'],'outcome':outcome,
                'mapped_area_m2':site['area_m2'],'scenario_capacity_mwp':site['scenario_capacity_mwp'],
                'modeled_project_mwp':site['project_mwp'] if site['solar'] else None,
                'target_fits_scenario':fit,'annual_mwh':site['solar']['annual_mwh'] if site['solar'] else None,'ice_risk':site.get('ice_risk'),'protected_area':site.get('protected_area'),
                'next_steps':'Verify seasonal water extent, permits, ecology, engineering and grid capacity.'})
        result["counts"] = {s: sum(x["status"] == s for x in result["sites"]) for s in ("desktop_eligible", "needs_review", "excluded")}
        result["sensitivity"] = [{"coverage": min(1, config["assumptions"]["coverage"]*factor),
            "description": "Assumption-only coverage sensitivity; not a safe coverage recommendation",
            "scenario_capacity_mwp": sum(capacity(x["scenario_base_area_m2"], min(1,config["assumptions"]["coverage"]*factor), config["assumptions"]["density"]) for x in candidates)} for factor in (0.5,1,1.5)]
        result["limitations"].append("Sensitivity totals cover only non-excluded, fully contained, nonduplicate candidates; not legal regional potential.")
        result["status"] = "complete" if result["sites"] else "partial"
        self.log("Report", "Preparing evidence-linked report; unresolved sites are not construction recommendations", "success")
        return result


LOCAL_TZ = {"Malaysia": "Asia/Kuala_Lumpur", "China": "Asia/Shanghai"}


def economics_section(inputs, sites, escape) -> str:
    """Readable economics table for the report; numbers come from science.economics."""
    if not inputs:
        return "No economic scenario was entered for this run."
    cur = inputs.get("currency", "")
    money = lambda v: "—" if v is None else f"{v:,.0f}"
    year = lambda v: "Not recovered within lifetime" if v is None else f"{v} years"
    rows = [x for x in sites if x.get("economics")]
    if not rows:
        return "An economic scenario was entered, but no site had modeled energy, so nothing was calculated."
    text = (f"User inputs ({cur}): CAPEX {inputs['capex_kw']:,} per kWp; OPEX {inputs['opex_kw']:,} per kWp per year; "
            f"electricity price {inputs['tariff']} per kWh; discount rate {inputs['discount']:.1%}; lifetime {inputs['years']} years; "
            f"annual degradation {inputs['degradation']:.2%}.\n\n"
            f"| Site | CAPEX ({cur}) | Annual OPEX ({cur}) | Year-1 revenue ({cur}) | NPV ({cur}) | LCOE ({cur}/kWh) | Simple payback | Discounted payback | Result |\n"
            "|---|---:|---:|---:|---:|---:|---:|---:|---|\n")
    for x in rows:
        e = x["economics"]
        verdict = "Recovers costs (LCOE below price)" if e["npv"] >= 0 else "Does not recover costs (LCOE above price)"
        text += (f"| {escape(x['name'])} | {money(e['capex'])} | {money(e['annual_opex'])} | {money(e['year1_revenue'])} | {money(e['npv'])} | "
                 f"{e['lcoe']:.3f} | {year(e['simple_payback_year'])} | {year(e['discounted_payback_year'])} | {verdict} |\n")
    return text + "\nBasis: " + rows[0]["economics"]["basis"] + ". Economic scenarios assume full export and are not investment forecasts."


STATUS_LABEL = {"needs_review": "Needs review", "desktop_eligible": "Desktop-eligible", "excluded": "Excluded"}
ASSUMPTION_ROWS = [  # key, plain-language name, formatter
    ("eligible_fraction", "Share of the water area assumed usable", lambda v: f"{v:.0%}"),
    ("coverage", "Share of the usable area covered by panels", lambda v: f"{v:.0%}"),
    ("density", "Panel power per square metre of covered water", lambda v: f"{v:g} W/m²"),
    ("tilt", "Panel tilt", lambda v: f"{v:g}°"),
    ("azimuth", "Panel direction (180° = facing south)", lambda v: f"{v:g}°"),
    ("albedo", "Ground (water) reflectance", lambda v: f"{v:g}"),
    ("u0", "Module heat-loss coefficient U0 (Faiman)", lambda v: f"{v:g} W/m²K"),
    ("u1", "Module heat-loss coefficient U1, wind (Faiman)", lambda v: f"{v:g} W·s/m³K"),
    ("gamma", "Power temperature coefficient", lambda v: f"{v*100:.2f} %/°C"),
    ("loss_pct", "System losses (wiring, soiling, mismatch)", lambda v: f"{v:g}%"),
    ("dc_ac", "DC/AC ratio", lambda v: f"{v:g}"),
    ("inverter_eff", "Inverter efficiency", lambda v: f"{v:.0%}"),
]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _num(v, digits=1):
    return "—" if v is None else f"{v:,.{digits}f}"


def _source_use(src: dict) -> str:
    name = str(src.get("name", ""))
    if "boundary" in name.lower() or "GeoJSON" in name:
        return "Outline of the assessed water body"
    if "Overpass" in name or "OpenStreetMap" in name:
        return f"Lake and reservoir outlines ({src.get('returned_features', '?')} found); protected-area check"
    if "NASA" in name or "PVGIS" in name:
        start, end = (src.get("metadata") or {}).get("start"), (src.get("metadata") or {}).get("end")
        period = f", {start[:4]}" if start and end and start[:4] == end[:4] else ""
        return f"Hourly sunlight, air temperature and wind{period}" + (f" for site {src['site_id']}" if src.get("site_id") else "")
    if "Crossref" in name:
        return "Titles of related papers (metadata only)"
    return src.get("data_class") or "—"


def report_markdown(result: dict) -> str:
    c = result["config"]
    sections = ["Executive Summary", "Research Objectives", "Study Area", "Literature Review", "Data Sources", "Methodology",
        "Regional Water Body Screening", "Site Suitability Assessment", "Top Recommended Sites", "Detailed Solar Energy Analysis",
        "Grid Connection Analysis", "Hydro-Solar Complementarity", "Techno-Economic Analysis", "Engineering and Environmental Assessment",
        "Uncertainty and Sensitivity Analysis", "Comparative Analysis", "Final Recommendations", "Research Limitations", "References", "Appendix"]
    escape = lambda x: str(x).replace("|", "\\|").replace("\n", " ")
    sites = result["sites"]
    names = {x["id"]: x["name"] for x in sites}
    status = lambda x: STATUS_LABEL.get(x, str(x).replace("_", " ").capitalize())
    modeled = [x for x in sites if x.get("solar")]
    best = max(modeled, key=lambda x: x["solar"]["annual_mwh"]) if modeled else None
    table = ("| Water body | Status | Water area (ha) | Scenario limit (MWp) | Modelled project (MWp) | Energy (MWh/year) |\n"
             "|---|---|---:|---:|---:|---:|\n" + "\n".join(
        f"| {escape(x['name'])} | {status(x['status'])} | {_num(x['area_m2'] / 1e4, 2)} | {_num(x['scenario_capacity_mwp'], 2)} | "
        f"{_num(x['project_mwp'], 2) if x.get('solar') else '—'} | {_num(x['solar']['annual_mwh'], 1) if x.get('solar') else 'Not modelled'} |" for x in sites))
    lat0, lon0, lat1, lon1 = c["bbox"]
    place = escape(c["region"]) if str(c["region"]).endswith(c["country"]) else f"{escape(c['region'])}, {c['country']}"
    if best:
        headline = (f"Best modelled result: **{escape(best['name'])}**, {_num(best['area_m2'] / 1e4, 1)} ha of mapped water, "
                    f"scenario limit {_num(best['scenario_capacity_mwp'], 2)} MWp. A {_num(best['project_mwp'], 2)} MWp floating PV system "
                    f"would produce about **{_num(best['solar']['annual_mwh'], 0)} MWh a year** (before grid losses; "
                    f"{_num(best['solar']['specific_yield_kwh_kwp'], 0)} kWh per kWp). Status: {status(best['status'])}.")
    else:
        headline = "No water body received an energy simulation in this run; see sections 7 and 18."
    content = {
        "Executive Summary": (f"This is a desktop screening of floating solar on {len(sites)} water bod{'y' if len(sites) == 1 else 'ies'} in "
            f"{place}. {headline}\n\nNo site is approved for construction: permits, ecology, water depth "
            f"and grid capacity are not verified.\n\nRun ID {result['id']} · created {result['created_at'][:16].replace('T', ' ')} UTC · "
            f"produced by: {result['planner']}." + ("\n\nNotes:\n" + "\n".join("- " + escape(w) for w in result["warnings"]) if result["warnings"] else "")),
        "Research Objectives": ((f"Fixed project size: assess a {_num(c['target_mwp'], 2)} MWp floating PV system on the selected water bod{'y' if len(sites) == 1 else 'ies'}."
                                 if c["mode"] == "B" else "Regional screening: find water bodies and estimate their scenario capacity; no fixed project size.")
            + ("\n\nRequest made in the AI chat; the agent chose the water body and called this assessment." if str(c["prompt"]).startswith("Conversation tool assessment")
               else f"\n\nRequest as entered: “{escape(c['prompt'])}”" if str(c["prompt"]).strip() else "")),
        "Study Area": (f"{place}. Study window: latitude {lat0:.4f}° to {lat1:.4f}°, longitude {lon0:.4f}° to {lon1:.4f}°.\n\n"
            f"{result['scope']}"),
        "Literature Review": ("The method rests on the five references in section 19 (World Bank floating solar handbook, pvlib, IEA PVPS floating PV report, "
            "NASA POWER and PVGIS documentation). Papers found by an automatic literature search are listed below by title only; they were not read in full "
            "and were not used to set any parameter.\n\n" + ("\n".join(f"- {escape(x.get('title', ''))} ({x.get('year', 'n.d.')}). {x.get('url', '')}"
            for x in result.get("discovered_literature", [])[:5]) or "- None found.")),
        "Data Sources": ("| Data | What it provided | Retrieved (UTC) | Licence |\n|---|---|---|---|\n" + "\n".join(
            f"| {escape(x.get('name', ''))} | {escape(_source_use(x))} | {str(x.get('retrieved_at', '—'))[:16].replace('T', ' ')} | {escape(x.get('license', '—'))} |"
            for x in result["sources"]) + "\n\nThe full request addresses and SHA-256 checksums of every download are in the audit file (JSON), so each input can be checked."),
        "Methodology": ("1. Water area: geodesic area of the mapped outline on the WGS84 ellipsoid (PyProj); mapped islands removed.\n"
            "2. Scenario capacity limit = water area × usable share × panel coverage × power density.\n"
            "3. Energy: a full year of hourly weather (8,760 hours) through pvlib: Erbs split of sunlight, isotropic sky, Faiman module temperature, "
            "PVWatts DC and inverter models [2, 3, 4, 5]. No extra cooling gain from the water is assumed.\n\n"
            "Assumed values (screening assumptions, not site measurements; they can be changed in the research workspace):\n\n"
            "| Parameter | Value |\n|---|---:|\n" + "\n".join(f"| {label} | {fmt(c['assumptions'][k])} |" for k, label, fmt in ASSUMPTION_ROWS if k in c["assumptions"])),
        "Regional Water Body Screening": table,
        "Site Suitability Assessment": ("Ranking uses one transparent rule: the largest scenario capacity for regional screening, or the highest modelled yield per kWp "
            "for a fixed project size. It is not a multi-criteria GIS suitability study, and no ranking is claimed to be optimal. "
            f"At most {c.get('detail_limit', '?')} water bod{'y' if c.get('detail_limit') == 1 else 'ies'} received a full hourly simulation in this run."),
        "Top Recommended Sites": ("No construction approvals: no site is recommended for construction.\n\n"
            "Worth further investigation (not verified as suitable): " + (", ".join(escape(names.get(i, i)) for i in result["investigation_priority_ids"]) or "none") + ".\n\n"
            "Desktop shortlist (passed every desktop check): " + (", ".join(escape(names.get(i, i)) for i in result["desktop_shortlist_ids"]) or "none") + "."),
        "Detailed Solar Energy Analysis": ("Energy is AC output before grid losses or curtailment, from a simulation, not a measurement.\n\n" + ("\n\n".join(
            f"**{escape(x['name'])}** · {_num(x['project_mwp'], 2)} MWp DC, inverter {_num(x['solar']['ac_rating_mw'], 2)} MW AC\n\n"
            f"- Annual energy: {_num(x['solar']['annual_mwh'], 1)} MWh\n- Specific yield: {_num(x['solar']['specific_yield_kwh_kwp'], 0)} kWh per kWp\n"
            f"- Capacity factor: {x['solar']['capacity_factor_dc']:.1%}\n\n"
            "| " + " | ".join(MONTHS) + " |\n|" + "---:|" * 12 + "\n| " + " | ".join(_num(v, 1) for v in x["solar"]["monthly_mwh"]) + " |\n\n"
            "Monthly energy in MWh. " + (f"All 8,760 hourly values: file {x['hourly_file']} (local time and UTC columns)." if x.get("hourly_file") else "")
            for x in modeled) or "No site was modelled.")),
        "Grid Connection Analysis": "No grid capacity data were available. Whether the grid can take this energy, and how much would be curtailed, is not verified.",
        "Hydro-Solar Complementarity": "Not part of this run. The AI chat has a separate hydro + solar tool for hydropower dams with a known grid connection.",
        "Techno-Economic Analysis": economics_section(c.get("economics"), sites, escape),
        "Engineering and Environmental Assessment": "No water-depth, mooring, wind-wave, ecological or local permit checks were done.\n\n" + "\n".join(
            f"- {escape(x['name'])}: {'; '.join(x['reasons']) or 'User-declared evidence; not independently verified'}" for x in sites),
        "Uncertainty and Sensitivity Analysis": ("How the total scenario capacity changes with panel coverage (all other assumptions fixed). "
            "This tests an assumption; it is not a recommended coverage and not a statistical confidence interval.\n\n"
            "| Panel coverage | Scenario capacity (MWp) |\n|---:|---:|\n" + "\n".join(
            f"| {x['coverage']:.0%} | {_num(x['scenario_capacity_mwp'], 2)} |" for x in result.get("sensitivity", []))),
        "Comparative Analysis": ("Modelled water bodies ranked by energy per kWp:\n\n| Water body | Specific yield (kWh/kWp) | Energy (MWh/year) |\n|---|---:|---:|\n" + "\n".join(
            f"| {escape(x['name'])} | {_num(x['solar']['specific_yield_kwh_kwp'], 0)} | {_num(x['solar']['annual_mwh'], 1)} |"
            for x in sorted(modeled, key=lambda x: -x["solar"]["specific_yield_kwh_kwp"]))) if len(modeled) > 1
            else ("Only one water body was modelled in this run, so there is nothing to compare; see the table in section 7." if modeled else "No water body was modelled in this run, so there is nothing to compare."),
        "Final Recommendations": "Before any decision, verify restrictions and permits, the stable water area, water depth and engineering conditions, and grid capacity.\n\n" + "\n".join(
            f"- {escape(x['name'])}: {x['outcome']}. Scenario limit {_num(x['scenario_capacity_mwp'], 2)} MWp"
            + (f"; modelled {_num(x.get('modeled_project_mwp'), 2)} MWp project, about {_num(x['annual_mwh'], 0)} MWh a year." if x.get("annual_mwh") is not None else "; no energy simulation.")
            for x in result.get("conclusions", [])),
        "Research Limitations": "\n".join("- " + x for x in result["limitations"]),
        "References": "\n".join(f"{i+1}. {x['title']}. {x['url']}" for i, x in enumerate(result["references"])),
        "Appendix": ("**Terms used**\n\n- MWp: peak DC power of the panels under standard test conditions.\n- MWh/year: modelled AC energy in one year, before grid losses.\n"
            "- Specific yield: annual energy per kWp of panels; compares sites of different size.\n- Capacity factor: average output as a share of peak DC power.\n"
            "- Scenario limit: largest size the assumed share of the water area could hold; not an engineering design.\n"
            "- Needs review: evidence is missing (permits, ecology, depth, grid); not a rejection and not an approval.\n\n"
            "**Map workflow and boundary records**\n\n" + "\n".join(
            f"- {escape(x['name'])}: {escape((x.get('boundary_record') or {}).get('method', 'boundary record not available'))}; "
            f"retrieved {str((x.get('boundary_record') or {}).get('retrieved_at', '—'))[:16].replace('T', ' ')} UTC; "
            f"{escape((x.get('boundary_record') or {}).get('review', 'not confirmed on site'))}." for x in sites)
            + "\n\nAll numbers come from Python code (pvlib, PyProj, pandas); the language model never calculates. The audit file (JSON) holds the full inputs, "
            "sources and tool log of this run."),
    }
    return "# AquaSolar AI preliminary assessment\n\n" + "\n\n".join(f"## {i+1}. {name}\n\n{content[name]}" for i, name in enumerate(sections)) + "\n"


REPORT_CSS = """body{font:15px/1.55 "Segoe UI",Arial,sans-serif;color:#1d2a33;max-width:900px;margin:32px auto;padding:0 24px}
h1{font-size:26px;color:#0b5563;border-bottom:3px solid #0b5563;padding-bottom:8px}h2{font-size:19px;color:#0b5563;margin-top:28px;border-bottom:1px solid #d5e2e6;padding-bottom:4px}
table{border-collapse:collapse;margin:10px 0;width:100%;font-size:13.5px}th,td{border:1px solid #c9d6da;padding:5px 8px;text-align:left;vertical-align:top}
th{background:#e8f1f3}td.n,th.n{text-align:right;white-space:nowrap}ul,ol{padding-left:22px}a{color:#0b5563;word-break:break-all}
.note{background:#f3f7f8;border-left:4px solid #0b5563;padding:8px 12px;font-size:13px;color:#44545c}
@media print{body{margin:0;max-width:none}.note{display:none}h2{break-after:avoid}table,tr{break-inside:avoid}}"""


def _inline(text: str) -> str:
    import html as _h
    import re as _re
    s = _h.escape(text, quote=False)
    s = _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = _re.sub(r"(https?://[^\s<)|]+)", r'<a href="\1">\1</a>', s)
    return s


def report_html(markdown: str) -> str:
    """Render the report's own Markdown subset (headings, paragraphs, lists, tables, bold, links) as a standalone page."""
    import html as _h
    import re as _re
    lines = markdown.replace("\r\n", "\n").split("\n")
    out, i, title = [], 0, "AquaSolar AI preliminary assessment"
    split = lambda row: [c.replace("\\|", "|").strip() for c in _re.split(r"(?<!\\)\|", row.strip().strip("|"))]
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("# "):
            title = line[2:].strip(); out.append(f"<h1>{_inline(title)}</h1>"); i += 1
        elif line.startswith("## "):
            out.append(f"<h2>{_inline(line[3:])}</h2>"); i += 1
        elif line.lstrip().startswith("|") and i + 1 < len(lines) and _re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            head, align = split(line), split(lines[i + 1]); i += 2
            num = [a.endswith(":") for a in align]
            cell = lambda tag, v, k: f'<{tag}{" class=n" if k < len(num) and num[k] else ""}>{_inline(v)}</{tag}>'
            rows = [f"<tr>{''.join(cell('th', v, k) for k, v in enumerate(head))}</tr>"]
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(f"<tr>{''.join(cell('td', v, k) for k, v in enumerate(split(lines[i])))}</tr>"); i += 1
            out.append("<table>" + "".join(rows) + "</table>")
        elif _re.match(r"^\s*[-*] ", line) or _re.match(r"^\s*\d+\. ", line):
            ordered = bool(_re.match(r"^\s*\d+\. ", line)); items = []
            while i < len(lines) and (_re.match(r"^\s*\d+\. ", lines[i]) if ordered else _re.match(r"^\s*[-*] ", lines[i])):
                items.append("<li>" + _inline(_re.sub(r"^\s*(\d+\.|[-*]) ", "", lines[i])) + "</li>"); i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not lines[i].startswith("#") and not lines[i].lstrip().startswith("|") \
                    and not _re.match(r"^\s*([-*]|\d+\.) ", lines[i]):
                para.append(lines[i].strip()); i += 1
            out.append("<p>" + "<br>".join(_inline(p) for p in para) + "</p>")
    note = ('<p class="note">To save as PDF: press Ctrl+P (Cmd+P on Mac) and choose "Save as PDF". '
            "This note is not printed.</p>")
    return (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>{_h.escape(title)}</title>'
            f"<style>{REPORT_CSS}</style></head><body>{note}{''.join(out)}</body></html>\n")
