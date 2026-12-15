"""Bounded public data access with caching, retry and provenance."""
import hashlib
import json
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from shapely.geometry import LineString, Polygon, mapping, shape
from shapely.ops import polygonize, unary_union

# Public Overpass servers, tried in order: a busy main server (HTTP 502/504) falls back to a mirror.
OVERPASS_SERVERS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
                    "https://overpass.private.coffee/api/interpreter")
RETRY_WAITS = (2, 5, 10)  # seconds between attempts on one server


def tls_context() -> ssl.SSLContext:
    """System certificates plus certifi's bundle (python.org Python on macOS ships without system roots)."""
    context = ssl.create_default_context()
    try:
        import certifi
        context.load_verify_locations(certifi.where())
    except (ImportError, OSError):
        pass
    return context


# Multi-part (relation) waters of these kinds are river courses, not project sites, and can be huge.
RIVER_LIKE = "^(river|canal|stream|ditch|drain|riverbank|oxbow|rapids|lock)$"


def protected_kind(tags: dict):
    if tags.get("boundary") == "national_park":
        return "national park"
    if tags.get("leisure") == "nature_reserve":
        return "nature reserve"
    if tags.get("boundary") == "protected_area":
        return "protected area" + (f" (class {tags['protect_class']})" if tags.get("protect_class") else "")
    if tags.get("heritage"):
        return "heritage site"
    return None


def relation_polygon(item: dict):
    """Join an OSM multipolygon relation's member ways into one valid (Multi)Polygon; islands removed.

    Returns a GeoJSON geometry, or None when the rings do not close (incomplete data is never guessed)."""
    outer, inner = [], []
    for m in item.get("members", []):
        if m.get("type") != "way":
            continue
        pts = [(p["lon"], p["lat"]) for p in m.get("geometry") or [] if p]
        if len(pts) < 2:
            continue
        (inner if m.get("role") == "inner" else outer).append(LineString(pts))
    if not outer:
        return None
    faces = list(polygonize(unary_union(outer)))
    if not faces:
        return None
    geom = unary_union(faces)
    if inner:
        holes = list(polygonize(unary_union(inner)))
        if holes:
            geom = geom.difference(unary_union(holes))
    if geom.is_empty or not geom.is_valid or geom.geom_type not in ("Polygon", "MultiPolygon"):
        return None
    return mapping(geom)


def _same_as_relation(ring, relations) -> bool:
    try:
        way = shape({"type": "Polygon", "coordinates": [ring]})
        if not way.is_valid or way.area == 0:
            return False
        return any(r.intersection(way).area / way.area > 0.95 and way.area / r.area > 0.8 for r in relations)
    except Exception:
        return False


class PublicClient:
    def __init__(self, cache: Path):
        self.cache = cache
        cache.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.last = 0.0
        self.tls = tls_context()

    def overpass(self, query: str) -> tuple[dict, dict]:
        """Run one Overpass query: two attempts on each public server, main server first."""
        data, errors = urllib.parse.urlencode({"data": query}).encode(), []
        for i, url in enumerate(OVERPASS_SERVERS):
            try:
                raw, source = self.get(url, {}, data, attempts=2 if i == 0 else 1, cache_id="overpass")
                return raw, {**source, "server": url}
            except RuntimeError as exc:
                errors.append(f"{urllib.parse.urlparse(url).hostname}: {exc}")
        raise RuntimeError("All public OpenStreetMap (Overpass) servers are busy or down (" + "; ".join(errors)
                           + "). Nothing was calculated; try again in a few minutes") from None

    def get(self, url: str, params: dict, data: bytes | None = None, attempts: int = 4, cache_id: str | None = None) -> tuple[dict, dict]:
        request_url = url + ("?" + urllib.parse.urlencode(params) if params else "")
        key = hashlib.sha256((cache_id or request_url).encode() + (data or b"")).hexdigest()
        path = self.cache / (key + ".json")
        if path.exists() and time.time() - path.stat().st_mtime < 7 * 86400:
            record = json.loads(path.read_text(encoding="utf-8"))
            return record["data"], {**record["source"], "cache_hit": True}
        last = attempts - 1
        for attempt in range(attempts):
            with self.lock:
                time.sleep(max(0, 1.1 - (time.monotonic() - self.last)))
                self.last = time.monotonic()
            request = urllib.request.Request(request_url, data=data,
                headers={"User-Agent": "AquaSolarResearch/0.1 (local desktop research prototype)", "Accept": "application/json"})
            try:
                with urllib.request.urlopen(request, timeout=45, context=self.tls) as response:
                    raw = response.read(16 * 1024 * 1024 + 1)
                if len(raw) > 16 * 1024 * 1024:
                    raise ValueError("Provider response exceeds 16 MB prototype limit")
                try:
                    result = json.loads(raw)
                except ValueError:
                    # A busy server can answer 200 with an HTML or XML error page: treat it as a failed attempt.
                    if attempt == last:
                        raise RuntimeError("Provider returned an unreadable (non-JSON) response") from None
                    time.sleep(RETRY_WAITS[min(attempt, len(RETRY_WAITS) - 1)])
                    continue
                source = {"url": request_url, "retrieved_at": datetime.now(timezone.utc).isoformat(),
                          "sha256": hashlib.sha256(raw).hexdigest(), "cache_hit": False}
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps({"data": result, "source": source}), encoding="utf-8")
                tmp.replace(path)
                return result, source
            except urllib.error.HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504) or attempt == last:
                    raise RuntimeError(f"Provider HTTP {exc.code}") from None
                retry = exc.headers.get("Retry-After", str(RETRY_WAITS[min(attempt, len(RETRY_WAITS) - 1)]))
                try:
                    wait = float(retry)
                except ValueError:
                    raise RuntimeError("Provider requests delayed retry; try again later") from None
                if wait > 10:
                    raise RuntimeError("Provider rate limit; retry later") from None
                time.sleep(max(RETRY_WAITS[min(attempt, len(RETRY_WAITS) - 1)], wait))
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                if attempt == last:
                    reason = getattr(exc, "reason", None)
                    hint = " (certificate check failed: see SUBMISSION-README)" if isinstance(reason, ssl.SSLError) else ""
                    raise RuntimeError(f"Provider unavailable: {type(exc).__name__}{hint}") from None
                time.sleep(RETRY_WAITS[min(attempt, len(RETRY_WAITS) - 1)])
        raise RuntimeError("Provider failed")

    def waterbodies(self, bbox: list[float]) -> tuple[list, dict]:
        south, west, north, east = bbox
        region = f"{south},{west},{north},{east}"
        query = (f'[out:json][timeout:40];(way["natural"="water"]({region});way["landuse"="reservoir"]({region});'
                 f'relation["natural"="water"]["water"!~"{RIVER_LIKE}"]({region});relation["landuse"="reservoir"]({region}););out geom;')
        raw, source = self.overpass(query)
        if raw.get("remark"):
            raise RuntimeError("Overpass returned a partial/error response: narrow the study window")
        source.update({"name": "OpenStreetMap via Overpass", "license": "ODbL 1.0",
                       "license_url": "https://www.openstreetmap.org/copyright", "query": query,
                       "snapshot": raw.get("osm3s", {}).get("timestamp_osm_base"),
                       "coverage": "Closed ways and multipolygon relations (river-course relations excluded); unmapped waters omitted. Not an exhaustive inventory."})
        features, skipped = [], 0
        relations = []
        for item in raw.get("elements", []):
            if item.get("type") != "relation":
                continue
            geometry = relation_polygon(item)
            if geometry is None:
                skipped += 1
                continue
            tags = item.get("tags", {})
            g = shape(geometry)  # outline with islands filled, for duplicate checks
            relations.append(unary_union([Polygon(p.exterior) for p in (g.geoms if g.geom_type == "MultiPolygon" else [g])]))
            features.append({"type": "Feature", "geometry": geometry,
                "properties": {"id": f"osm-relation-{item['id']}", "name": tags.get("name:en") or tags.get("name") or f"Unnamed water {item['id']}",
                    "water_type": tags.get("water", "reservoir" if tags.get("landuse") == "reservoir" else "unknown"),
                    "source": f"https://www.openstreetmap.org/relation/{item['id']}", "license": "ODbL 1.0", "osm_type": "multipolygon relation",
                    "data_class": "Proxy Data", "legal_status": "unknown", "grid_status": "unknown",
                    "environmental_status": "unknown", "engineering_status": "unknown"}})
        for item in raw.get("elements", []):
            if item.get("type") == "relation":
                continue
            nodes, coords = item.get("nodes", []), item.get("geometry", [])
            if len(nodes) < 4 or nodes[0] != nodes[-1] or len(coords) != len(nodes):
                skipped += 1
                continue
            ring = [[p["lon"], p["lat"]] for p in coords]
            tags = item.get("tags", {})
            if relations and _same_as_relation(ring, relations):
                continue  # the same lake is also mapped as a relation; keep the relation (it has the islands)
            features.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]},
                "properties": {"id": f"osm-way-{item['id']}", "name": tags.get("name:en") or tags.get("name") or f"Unnamed water {item['id']}",
                    "water_type": tags.get("water", "reservoir" if tags.get("landuse") == "reservoir" else "unknown"),
                    "source": f"https://www.openstreetmap.org/way/{item['id']}", "license": "ODbL 1.0",
                    "data_class": "Proxy Data", "legal_status": "unknown", "grid_status": "unknown",
                    "environmental_status": "unknown", "engineering_status": "unknown"}})
        source["skipped_open_ways"] = skipped
        source["returned_features"] = len(features)
        if len(features) > 300:
            raise RuntimeError("More than 300 water polygons returned; narrow the study window")
        self.screen_protected(features, bbox, source)
        return features, source

    def protected_areas(self, bbox: list[float]) -> tuple[list, dict]:
        """Mapped protected, park and heritage areas touching the window (OSM; not an exhaustive legal register)."""
        south, west, north, east = bbox
        r = f"{south},{west},{north},{east}"
        query = (f'[out:json][timeout:40];(way["boundary"~"^(protected_area|national_park)$"]({r});'
                 f'relation["boundary"~"^(protected_area|national_park)$"]({r});way["leisure"="nature_reserve"]({r});'
                 f'relation["leisure"="nature_reserve"]({r});relation["heritage"]({r}););out geom;')
        raw, source = self.overpass(query)
        areas = []
        for item in raw.get("elements", []):
            tags = item.get("tags", {})
            kind = protected_kind(tags)
            if not kind:
                continue
            if item.get("type") == "relation":
                geometry = relation_polygon(item)
            else:
                coords = item.get("geometry", [])
                ring = [(p["lon"], p["lat"]) for p in coords if p]
                geometry = {"type": "Polygon", "coordinates": [ring]} if len(ring) >= 4 and ring[0] == ring[-1] else None
            if geometry is None:
                continue
            g = shape(geometry)
            if not g.is_valid or g.is_empty:
                continue
            areas.append({"shape": g, "name": tags.get("name:en") or tags.get("name") or "unnamed area", "kind": kind,
                          "source": f"https://www.openstreetmap.org/{item['type']}/{item['id']}"})
        return areas, {**source, "query": query}

    def screen_protected(self, features: list, bbox: list[float], source: dict) -> None:
        """Flag water bodies lying mostly inside a mapped protected or heritage area; they are excluded later."""
        try:
            areas, _ = self.protected_areas(bbox)
        except RuntimeError as exc:
            source["protected_check"] = f"unavailable this time ({exc}); protected status unknown"
            for f in features:
                f["properties"]["protected_check"] = "unavailable"
            return
        source["protected_check"] = (f"checked against {len(areas)} mapped protected, park or heritage areas in OpenStreetMap; "
                                     "not exhaustive (drinking-water protection zones are rarely mapped)")
        for f in features:
            props = f["properties"]
            water = shape(f["geometry"])
            best = None
            for a in areas:
                if not water.intersects(a["shape"]):
                    continue
                share = water.intersection(a["shape"]).area / water.area if water.area else 0
                if share >= 0.5 and (best is None or share > best[0]):
                    best = (share, a)
            if best:
                share, a = best
                props["protected_area"] = {"name": a["name"], "kind": a["kind"], "share": round(share, 3), "source": a["source"]}
                props["environmental_status"] = "prohibited"
                props["protected_check"] = "inside"
            else:
                props["protected_check"] = "clear_of_mapped_areas"

    def weather(self, lat: float, lon: float, year: int, params: dict, log) -> tuple[pd.DataFrame, dict]:
        try:
            log("NASA POWER", "Requesting complete UTC hourly weather", "running")
            raw, source = self.get("https://power.larc.nasa.gov/api/temporal/hourly/point", {
                "parameters": "ALLSKY_SFC_SW_DWN,T2M,WS10M", "community": "RE", "latitude": round(lat, 5), "longitude": round(lon, 5),
                "start": f"{year}0101", "end": f"{year}1231", "format": "JSON", "time-standard": "UTC"})
            units = raw.get("parameters", {}).get("ALLSKY_SFC_SW_DWN", {}).get("units", "")
            # POWER hourly Wh/m2 integrated over one hour is numerically W/m2 mean.
            if units.lower().replace(" ", "") not in ("w/m^2", "w/m2", "wm-2", "wh/m^2", "wh/m2"):
                raise ValueError(f"Unsupported POWER irradiance unit: {units}")
            frame = pd.DataFrame(raw["properties"]["parameter"]).rename(columns={"ALLSKY_SFC_SW_DWN": "ghi", "T2M": "temp_air", "WS10M": "wind_speed"})
            frame.index = pd.to_datetime(frame.index, format="%Y%m%d%H", utc=True)
            frame = frame.sort_index()
            if (frame < -900).any().any():
                raise ValueError("POWER has missing-value sentinels")
            source.update({"name": "NASA POWER hourly", "data_class": "Estimated Data", "metadata": raw.get("header", {}),
                           "license": "NASA POWER public data; acknowledgment required", "units": raw.get("parameters", {})})
            return frame, source
        except (RuntimeError, ValueError, KeyError) as exc:
            log("Replan", f"NASA source unusable ({exc}); try PVGIS ERA5 hourly radiation", "warning")
        raw, source = self.get("https://re.jrc.ec.europa.eu/api/v5_3/seriescalc", {
            "lat": round(lat, 5), "lon": round(lon, 5), "startyear": year, "endyear": year,
            "raddatabase": "PVGIS-ERA5", "angle": params["tilt"], "aspect": params["azimuth"] - 180,
            "pvcalculation": 0, "outputformat": "json"})
        frame = pd.DataFrame(raw["outputs"]["hourly"])
        frame.index = pd.to_datetime(frame.pop("time"), format="%Y%m%d:%H%M", utc=True)
        frame = frame.rename(columns={"G(i)": "poa", "T2m": "temp_air", "WS10m": "wind_speed"}).sort_index()
        source.update({"name": "PVGIS 5.3 ERA5", "data_class": "Estimated Data", "license": "EC JRC reuse terms; attribution required",
                       "metadata": raw.get("inputs", {}), "limitation": "Different radiation model from NASA; source changes are disclosed."})
        return frame, source

    def literature(self, query: str) -> tuple[list, dict]:
        raw, source = self.get("https://api.crossref.org/works", {"query.bibliographic": query, "rows": 5})
        records = []
        for item in raw.get("message", {}).get("items", []):
            doi = item.get("DOI")
            if not doi:
                continue
            records.append({"title": (item.get("title") or ["Untitled"])[0], "doi": doi, "url": "https://doi.org/" + doi,
                "authors": [" ".join([a.get("given", ""), a.get("family", "")]).strip() for a in item.get("author", [])],
                "year": item.get("published", {}).get("date-parts", [[None]])[0][0],
                "journal": (item.get("container-title") or [""])[0], "reading_level": "Metadata only",
                "correction_status": "Update relation found; review required" if item.get("update-to") else "Not independently cleared"})
        source.update({"name": "Crossref REST metadata", "license": "Crossref metadata terms; no full text downloaded"})
        return records, source
