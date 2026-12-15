"""Deterministic scientific functions; no language-model arithmetic."""
import calendar
import math
from typing import Any

import numpy as np
import pandas as pd
import pvlib
from pyproj import Geod
from shapely.geometry import shape
from shapely.geometry.polygon import orient

GEOD = Geod(ellps="WGS84")


def number(value: Any, name: str, low: float, high: float) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric")
    try:
        value = float(value)
    except (ValueError, TypeError):
        raise ValueError(f"{name} must be numeric") from None
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return value


def area_m2(geometry: dict) -> float:
    geom = shape(geometry)
    if geom.geom_type not in ("Polygon", "MultiPolygon") or not geom.is_valid or geom.is_empty:
        raise ValueError("Expected a valid nonempty Polygon or MultiPolygon; geometry not auto-repaired")
    if not (-180 <= geom.bounds[0] <= geom.bounds[2] <= 180 and -85 <= geom.bounds[1] <= geom.bounds[3] <= 85):
        raise ValueError("Geometry must use longitude/latitude WGS84 within supported latitudes")
    polygons = [geom] if geom.geom_type == "Polygon" else geom.geoms
    area = sum(abs(GEOD.geometry_area_perimeter(orient(p, sign=1))[0]) for p in polygons)
    if not 0 < area < 1e11:
        raise ValueError("Waterbody area outside prototype range")
    return area


def capacity(area: float, coverage: float, density: float) -> float:
    return number(area, "area", 0, 1e11) * number(coverage, "coverage", 0, 1) * number(density, "density", 1, 500) / 1e6


def summarize_power(power: pd.Series, rated_kw: float, year: int) -> dict:
    expected = 8784 if calendar.isleap(year) else 8760
    if len(power) != expected or power.index.has_duplicates or not power.index.is_monotonic_increasing:
        raise ValueError("A complete, unique, ordered hourly calendar year is required")
    if not np.all(np.diff(power.index.asi8) == 3600 * 10**9):
        raise ValueError("Hourly data contains gaps or irregular intervals")
    if power.index[0].year != year or power.index[-1].year != year:
        raise ValueError("Weather year mismatch")
    if power.index.tz is None or not np.isfinite(power.to_numpy()).all() or (power < 0).any():
        raise ValueError("Invalid AC power or timezone")
    energy = float(power.sum())  # Interval-mean kW times exactly one hour.
    return {"annual_mwh": energy / 1000, "specific_yield_kwh_kwp": energy / rated_kw,
            "capacity_factor_dc": energy / (rated_kw * expected), "hours": expected,
            "monthly_mwh": [float(v) / 1000 for v in power.groupby(power.index.month).sum()],
            "daily_mwh": [{"date": str(k.date()), "mwh": float(v) / 1000} for k, v in power.resample("D").sum().items()]}


def simulate_pv(weather: pd.DataFrame, lat: float, lon: float, mwp: float, params: dict, year: int) -> tuple[dict, pd.Series]:
    """PVWatts scenario with documented thermal and loss assumptions; no FPV bonus."""
    required = ["temp_air", "wind_speed"] + (["poa"] if "poa" in weather else ["ghi"])
    if not all(c in weather for c in required) or not np.isfinite(weather[required].to_numpy()).all():
        raise ValueError("Weather has missing values; no automatic imputation")
    if (weather["wind_speed"] < 0).any() or ((weather["temp_air"] < -90) | (weather["temp_air"] > 65)).any():
        raise ValueError("Weather sentinel or physical-range error")
    irradiance = weather["poa"] if "poa" in weather else weather["ghi"]
    if (irradiance < 0).any() or (irradiance > 1600).any():
        raise ValueError("Irradiance outside accepted physical range")
    if "poa" in weather:
        poa = weather["poa"]
    else:
        solar = pvlib.solarposition.get_solarposition(weather.index, lat, lon)
        components = pvlib.irradiance.erbs(weather.ghi, solar.zenith, weather.index)
        poa = pvlib.irradiance.get_total_irradiance(params["tilt"], params["azimuth"], solar.zenith,
            solar.azimuth, components.dni, weather.ghi, components.dhi, albedo=params["albedo"])["poa_global"].clip(lower=0)
    # WS10M is a screening proxy for module-height wind, disclosed in the report.
    temperature = pvlib.temperature.faiman(poa, weather.temp_air, weather.wind_speed,
                                           u0=params["u0"], u1=params["u1"])
    pdc_w = pvlib.pvsystem.pvwatts_dc(poa, temperature, mwp * 1e6, params["gamma"])
    pdc_w = pdc_w.clip(lower=0) * (1 - params["loss_pct"] / 100)
    ac_rating_w = mwp * 1e6 / params["dc_ac"]
    inverter_pdc0 = ac_rating_w / params["inverter_eff"]
    pac_kw = pvlib.inverter.pvwatts(pdc_w, inverter_pdc0, eta_inv_nom=params["inverter_eff"]).clip(lower=0) / 1000
    result = summarize_power(pac_kw, mwp * 1000, year)
    result["model"] = "pvlib PVWatts + Faiman; screening scenario, no calibrated FPV cooling"
    result["ac_rating_mw"] = ac_rating_w / 1e6
    return result, pac_kw


def economics(mwp: float, annual_mwh: float, params: dict) -> dict:
    """Unlevered pre-tax cash flows. Currency is supplied by the user."""
    capex = number(params["capex_kw"], "CAPEX/kWp", 0.01, 1e8) * mwp * 1000
    opex = number(params["opex_kw"], "OPEX/kWp/year", 0, 1e7) * mwp * 1000
    tariff = number(params["tariff"], "tariff", 0, 1e5)
    rate = number(params["discount"], "discount rate", 0, 0.5)
    degradation = number(params["degradation"], "degradation", 0, 0.1)
    years = int(number(params["years"], "lifetime", 1, 60))
    if annual_mwh <= 0:
        raise ValueError("Positive energy required for economics")
    energy = np.array([annual_mwh * 1000 * (1 - degradation) ** y for y in range(years)])
    discount = (1 + rate) ** np.arange(1, years + 1)
    cash = energy * tariff - opex
    cumulative = -capex + np.cumsum(cash)
    discounted = -capex + np.cumsum(cash / discount)
    def payback(series):
        return next((i + 1 for i, value in enumerate(series) if value >= 0), None)
    return {"capex": capex, "annual_opex": opex, "year1_revenue": float(energy[0] * tariff),
            "npv": float(-capex + (cash / discount).sum()),
            "lcoe": float((capex + (opex / discount).sum()) / (energy / discount).sum()),
            "simple_payback_year": payback(cumulative), "discounted_payback_year": payback(discounted),
            "currency": params["currency"], "basis": "Unlevered pre-tax scenario; full export assumed; excludes financing, replacement, taxes and salvage"}


def hydro_delivery(hydro: list, solar: list, grid_mw: float) -> dict:
    h, s = np.asarray(hydro, dtype=float), np.asarray(solar, dtype=float)
    if h.shape != s.shape or not h.size or not np.isfinite(h).all() or not np.isfinite(s).all():
        raise ValueError("Aligned finite hourly hydro and solar arrays required")
    grid = number(grid_mw, "grid capacity", 0, 1e6)
    if (h < 0).any() or (s < 0).any() or (h > grid).any():
        raise ValueError("Hydro alone exceeds grid capacity or input is negative")
    delivered = np.minimum(s, grid - h)
    return {"solar_delivered_mwh": float(delivered.sum()), "curtailed_mwh": float((s - delivered).sum()),
            "curtailment_fraction": float((s - delivered).sum() / s.sum()) if s.sum() else None}


def hydro_hybrid(pv_per_mw: list, hydro_mw: float, hydro_capacity_factor: float, pv_sizes_mw: list,
                 water_limit_mw: float | None, hours_per_day: int = 24) -> dict:
    """Share one existing grid connection C between a hydropower plant and floating PV.

    pv_per_mw: hourly AC output (MW) of 1 MWp of floating PV, ordered, whole local days.
    The connection C is taken as the hydro plant's capacity. Hydro energy per day is fixed
    by an assumed capacity factor (river inflow), but WHEN it is released is a choice.
    Two bounding dispatch cases are reported:
      flexible  - hydro holds water back while the sun shines (the lake acts as a battery);
                  unreleased water carries over to the next day; PV is only lost above C.
      must_run  - hydro runs flat all day; PV is lost whenever hydro + PV exceed C.
    Real operation lies between the two. No hydro storage limit or ecological flow rule is modelled.
    """
    profile = np.asarray(pv_per_mw, dtype=float)
    c = number(hydro_mw, "hydro capacity / grid connection", 0.01, 30000)
    cf = number(hydro_capacity_factor, "hydro capacity factor", 0.01, 1)
    if profile.ndim != 1 or not profile.size or profile.size % hours_per_day or not np.isfinite(profile).all() or (profile < 0).any():
        raise ValueError("A finite, nonnegative hourly PV profile of whole days is required")
    days = profile.size // hours_per_day
    daily_hydro = cf * c * hours_per_day
    flat_hydro = cf * c  # MW in every hour for must-run
    scenarios = []
    for size in pv_sizes_mw:
        p = number(size, "floating PV size", 0.001, 100000)
        pv = (profile * p).reshape(days, hours_per_day)
        pv_total = float(pv.sum())
        # Flexible: PV first up to C; hydro fills the remaining room, carrying unreleased water forward.
        pv_flex = np.minimum(pv, c)
        room = (c - pv_flex).sum(axis=1)
        carry, hydro_flex = 0.0, 0.0
        for d in range(days):
            water = daily_hydro + carry
            released = min(water, float(room[d]))
            hydro_flex += released
            carry = water - released
        # Must-run: hydro flat; PV takes what is left of the connection.
        pv_must = np.minimum(pv, c - flat_hydro)
        hydro_total = daily_hydro * days
        scenarios.append({
            "pv_mw": p, "pv_to_connection_ratio": round(p / c, 3),
            "exceeds_water_limit": None if water_limit_mw is None else bool(p > water_limit_mw + 1e-9),
            "pv_energy_mwh": pv_total,
            "flexible": {"pv_delivered_mwh": float(pv_flex.sum()),
                         "pv_curtailed_fraction": float((pv_total - pv_flex.sum()) / pv_total) if pv_total else None,
                         "hydro_delivered_mwh": hydro_flex,
                         "hydro_water_held_back_fraction": float(carry / hydro_total) if hydro_total else None},
            "must_run": {"pv_delivered_mwh": float(pv_must.sum()),
                         "pv_curtailed_fraction": float((pv_total - pv_must.sum()) / pv_total) if pv_total else None,
                         "hydro_delivered_mwh": hydro_total},
            "connection_energy_mwh_flexible": float(pv_flex.sum() + hydro_flex),
        })
    return {"connection_mw": c, "hydro_capacity_factor": cf, "hydro_energy_mwh": daily_hydro * days, "days": days,
            "water_limit_mw": water_limit_mw,
            "grid_limited_pv_mw": c if water_limit_mw is None else min(c, water_limit_mw),
            "scenarios": scenarios,
            "method": "Shared connection C = hydro capacity. Bounding cases: flexible hydro (lake as battery, unlimited "
                      "day-to-day storage) and must-run hydro (flat output). Real dispatch lies between them."}


def ice_risk(temp_air, pac_kw):
    """Months whose mean air temperature is below 0 C, and the modeled energy in them.

    The PV model does not reduce output for ice or snow; this flag makes that limitation visible
    instead of applying an invented derating factor."""
    monthly_temp = temp_air.groupby(temp_air.index.month).mean()
    months = [int(m) for m, t in monthly_temp.items() if t < 0]
    if not months:
        return None
    energy = pac_kw.groupby(pac_kw.index.month).sum() / 1000
    in_months = float(sum(energy.get(m, 0.0) for m in months))
    total = float(energy.sum())
    return {"freezing_months": months, "mean_temp_c": {str(m): round(float(monthly_temp[m]), 1) for m in months},
            "energy_mwh": round(in_months, 1), "share": round(in_months / total, 3) if total else None,
            "note": "Mean air temperature below 0 C: water may freeze and panels may carry snow; modeled energy for these months is not reduced."}
