"""Persistent data store and telemetry processor for evDash Kia/Hyundai."""

from __future__ import annotations

from datetime import datetime
import math
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store

from .const import (
    DOMAIN,
    MAX_ROUTE_POINTS,
    MAX_STORED_TRIPS,
    MAX_TRIP_POINTS,
    MIN_ROUTE_MOVE_M,
    SIGNAL_VEHICLE_UPDATE,
    SIGNAL_VERIFY_UPDATE,
    STORAGE_VERSION,
    TRIP_SPLIT_GAP_S,
)


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return distance in meters between two GPS coordinates."""
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = (
        math.sin(dp / 2.0) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    )
    return r * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
        return num if math.isfinite(num) else None
    except (TypeError, ValueError):
        return None


def _to_int(val: Any) -> int | None:
    num = _to_float(val)
    return int(round(num)) if num is not None else None


def _parse_float_csv(raw: Any, limit: int | None = None) -> list[float]:
    if isinstance(raw, list):
        vals = [f for x in raw if (f := _to_float(x)) is not None]
    elif isinstance(raw, str):
        vals = [f for part in raw.split(",") if (f := _to_float(part.strip())) is not None]
    else:
        return []
    return vals[:limit] if limit is not None else vals


def _extract_valid_cells(raw: list[float], max_cells: int) -> list[float]:
    out: list[float] = []
    zero_run = 0
    for v in raw[:max_cells]:
        if v <= 0.5:
            zero_run += 1
            if zero_run >= 2:
                break
        else:
            zero_run = 0
            out.append(round(v, 3))
    return out


def _fmt_ts(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def _fmt_day(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


class EvDashVehicleStore:
    """Holds live telemetry, GPS route points, and stored trips for one vehicle."""

    def __init__(
        self,
        hass: HomeAssistant,
        car_id: str,
        car_name: str,
        vin: str,
        max_cells: int,
    ) -> None:
        self.hass = hass
        self.car_id = car_id
        self.car_name = car_name
        self.vin = vin.upper().strip()
        self.max_cells = max_cells

        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}_{car_id}"
        )

        self.data: dict[str, Any] = {}
        self.dtc_count: int = 0
        self.dtc_codes: str = "OK (0)"

        self.lat: float | None = None
        self.lon: float | None = None
        self.alt: float | None = None
        self.speed_kmh: float = 0.0
        self.sats: int = 0
        self.wifi_ssid: str = ""

        self.route_day: str = ""
        self.route_points: list[list[Any]] = []  # [[lat, lon, ts, spd, "m5"], ...]
        self.route_km: float = 0.0

        self.trips: list[dict[str, Any]] = []
        self.selected_trip_id: str = ""

        self.last_ts: int = 0
        self.last_km: float = 0.0
        self.sync_ok: bool = False

    def update_config(self, car_name: str, vin: str, max_cells: int) -> None:
        """Update editable vehicle configuration options."""
        self.car_name = car_name
        self.vin = vin.upper().strip()
        self.max_cells = max_cells

    async def async_load(self) -> None:
        """Load persisted state from Home Assistant storage."""
        stored = await self._store.async_load()
        if not isinstance(stored, dict):
            return
        self.data = stored.get("data", {}) if isinstance(stored.get("data"), dict) else {}
        self.dtc_count = int(stored.get("dtc_count", 0))
        self.dtc_codes = str(stored.get("dtc_codes", "OK (0)"))
        self.lat = _to_float(stored.get("lat"))
        self.lon = _to_float(stored.get("lon"))
        self.alt = _to_float(stored.get("alt"))
        self.speed_kmh = _to_float(stored.get("speed_kmh")) or 0.0
        self.sats = int(stored.get("sats", 0))
        self.wifi_ssid = str(stored.get("wifi_ssid", ""))
        self.route_day = str(stored.get("route_day", ""))
        self.route_points = (
            stored.get("route_points", [])
            if isinstance(stored.get("route_points"), list)
            else []
        )
        self.route_km = float(stored.get("route_km", 0.0))
        self.trips = (
            stored.get("trips", []) if isinstance(stored.get("trips"), list) else []
        )
        self.selected_trip_id = str(stored.get("selected_trip_id", ""))
        self.last_ts = int(stored.get("last_ts", 0))
        self.last_km = float(stored.get("last_km", 0.0))
        self.sync_ok = bool(stored.get("sync_ok", False))
        if not self.selected_trip_id and self.trips:
            self.selected_trip_id = self.trips[0]["id"]

    async def _async_save(self) -> None:
        """Persist state asynchronously using HA delayed save."""
        payload = {
            "data": self.data,
            "dtc_count": self.dtc_count,
            "dtc_codes": self.dtc_codes,
            "lat": self.lat,
            "lon": self.lon,
            "alt": self.alt,
            "speed_kmh": self.speed_kmh,
            "sats": self.sats,
            "wifi_ssid": self.wifi_ssid,
            "route_day": self.route_day,
            "route_points": self.route_points[-MAX_ROUTE_POINTS:],
            "route_km": round(self.route_km, 2),
            "trips": self.trips[:MAX_STORED_TRIPS],
            "selected_trip_id": self.selected_trip_id,
            "last_ts": self.last_ts,
            "last_km": round(self.last_km, 2),
            "sync_ok": self.sync_ok,
        }
        self._store.async_delay_save(lambda: payload, 5.0)

    def _notify(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_VEHICLE_UPDATE.format(self.car_id))
        async_dispatcher_send(self.hass, SIGNAL_VERIFY_UPDATE)

    def _apply_record(self, payload: dict[str, Any]) -> None:
        ts = _to_int(payload.get("gpsTs"))
        if ts is None or ts < 1_700_000_000:
            ts = int(time.time())

        # Merge numeric / string fields into latest telemetry map
        for key in (
            "socPerc",
            "sohPerc",
            "batPowerKw",
            "batPowerAmp",
            "batVoltage",
            "batPowerKwh100",
            "tripKm",
            "speedKmh",
            "batMaxC",
            "batMinC",
            "batHeaterC",
            "batInletC",
            "batFanStatus",
            "auxVoltage",
            "auxPerc",
            "auxAmp",
            "indoorTemp",
            "extTemp",
            "gpsAlt",
            "gpsSat",
            "odoKm",
            "tireFL_bar",
            "tireFR_bar",
            "tireRL_bar",
            "tireRR_bar",
            "tireFL_C",
            "tireFR_C",
            "tireRL_C",
            "tireRR_C",
            "availDischargeKw",
            "availChargeKw",
            "motor1Rpm",
            "motor2Rpm",
            "cumulativeEnergyChargedKWh",
            "cumulativeEnergyDischargedKWh",
            "tripDischargedKWh",
            "tripChargedKWh",
            "batCellMinV",
            "batCellMaxV",
            "cellDiffMv",
        ):
            val = _to_float(payload.get(key))
            if val is not None:
                self.data[key] = round(val, 3)

        for key in ("gear", "vin", "wifiSsid", "deviceId", "fwVersion"):
            if key in payload and payload[key] is not None:
                self.data[key] = str(payload[key])

        fw_build = _to_int(payload.get("fwBuild"))
        if fw_build is not None:
            self.data["fwBuild"] = fw_build

        for key in ("chargingOn", "ignitionOn"):
            if key in payload:
                self.data[key] = bool(payload[key])

        if "wifiSsid" in payload and payload["wifiSsid"]:
            self.wifi_ssid = str(payload["wifiSsid"])

        # DTC codes
        if "dtcCount" in payload or "dtcCodes" in payload:
            cnt = _to_int(payload.get("dtcCount"))
            if cnt is not None:
                self.dtc_count = cnt
            codes = payload.get("dtcCodes")
            if isinstance(codes, str) and codes.strip():
                self.dtc_codes = codes.strip()
            elif cnt == 0:
                self.dtc_codes = "OK (0)"

        # Cell voltages
        if "cells" in payload:
            raw_cells = _parse_float_csv(payload.get("cells"), self.max_cells)
            valid_cells = _extract_valid_cells(raw_cells, self.max_cells)
            if valid_cells:
                self.data["cells"] = valid_cells
                self.data["cellCount"] = len(valid_cells)
                c_min = min(valid_cells)
                c_max = max(valid_cells)
                self.data["batCellMinV"] = round(c_min, 3)
                self.data["batCellMaxV"] = round(c_max, 3)
                self.data["cellDiffMv"] = int(round((c_max - c_min) * 1000.0))

        # Compute cell diff fallback if min/max provided without cells list
        if (
            "cellDiffMv" not in payload
            and _to_float(self.data.get("batCellMinV")) is not None
            and _to_float(self.data.get("batCellMaxV")) is not None
            and float(self.data["batCellMinV"]) > 0.5
        ):
            self.data["cellDiffMv"] = int(
                round((float(self.data["batCellMaxV"]) - float(self.data["batCellMinV"])) * 1000.0)
            )

        # Module temperatures
        if "modTemps" in payload:
            temps = _parse_float_csv(payload.get("modTemps"))
            if temps:
                self.data["modTemps"] = [round(t, 1) for t in temps]

        # Average trip consumption (kWh/100 km)
        trip_km = _to_float(self.data.get("tripKm")) or 0.0
        trip_dis = _to_float(self.data.get("tripDischargedKWh")) or 0.0
        trip_chg = _to_float(self.data.get("tripChargedKWh")) or 0.0
        if trip_km > 0.05:
            avg_cons = ((trip_dis - trip_chg) / trip_km) * 100.0
            self.data["avgTripKwh100"] = round(max(-99.9, min(199.9, avg_cons)), 2)

        # GPS coordinates & route tracking
        spd = _to_float(payload.get("speedKmh"))
        if spd is None:
            spd = _to_float(payload.get("gpsSpeed"))
        if spd is not None:
            self.speed_kmh = max(0.0, spd)
        sats = _to_int(payload.get("gpsSat"))
        if sats is not None:
            self.sats = sats
        alt = _to_float(payload.get("gpsAlt"))
        if alt is not None:
            self.alt = alt

        lat = _to_float(payload.get("gpsLat"))
        lon = _to_float(payload.get("gpsLon"))
        if lat is not None and lon is not None and abs(lat) <= 90.0 and abs(lon) <= 180.0:
            if not (lat == 0.0 and lon == 0.0):
                self.lat = lat
                self.lon = lon
                self._append_route_point(lat, lon, ts, self.speed_kmh)

        # Trip tracking (20m samples compatible with evdash_android)
        self._update_trip(ts, payload)

        if ts >= self.last_ts:
            self.last_ts = ts
        self.last_km = self.route_km
        self.sync_ok = True

    def _append_route_point(self, lat: float, lon: float, ts: int, spd: float) -> None:
        day_str = _fmt_day(ts)
        if day_str != self.route_day:
            self.route_day = day_str
            self.route_points = []
            self.route_km = 0.0

        if self.route_points:
            prev_lat, prev_lon, prev_ts = (
                self.route_points[-1][0],
                self.route_points[-1][1],
                self.route_points[-1][2],
            )
            move_m = _haversine_m(prev_lat, prev_lon, lat, lon)
            if move_m < MIN_ROUTE_MOVE_M:
                self.route_points[-1][2] = max(prev_ts, ts)
                return
            dt = ts - prev_ts
            if dt <= 0 or move_m / max(1, dt) <= 80.0:
                self.route_km += move_m / 1000.0

        self.route_points.append([round(lat, 6), round(lon, 6), ts, round(spd, 1), "m5"])
        if len(self.route_points) > MAX_ROUTE_POINTS:
            self.route_points = self.route_points[-MAX_ROUTE_POINTS:]

    def _update_trip(self, ts: int, payload: dict[str, Any]) -> None:
        trip_km = _to_float(payload.get("tripKm"))
        if trip_km is None:
            return
        inst = _to_float(payload.get("batPowerKwh100"))
        avg = _to_float(self.data.get("avgTripKwh100"))
        spd = _to_float(payload.get("speedKmh")) or self.speed_kmh
        pwr = _to_float(payload.get("batPowerKw")) or 0.0
        alt = _to_float(payload.get("gpsAlt"))
        soc = _to_float(payload.get("socPerc"))
        odo = _to_float(payload.get("odoKm"))
        dis = _to_float(payload.get("tripDischargedKWh"))
        chg = _to_float(payload.get("tripChargedKWh"))

        cur = self.trips[0] if self.trips else None
        start_new = False
        if cur is None:
            start_new = True
        else:
            last_ts = int(cur.get("_last_ts", ts))
            prev_km = float(cur.get("km", 0.0))
            if ts - last_ts > TRIP_SPLIT_GAP_S or (trip_km + 0.15 < prev_km):
                start_new = True

        if start_new:
            trip_id = f"{self.car_id}_{ts}"
            start_str = _fmt_ts(ts)
            new_trip: dict[str, Any] = {
                "id": trip_id,
                "label": f"{start_str} (0.00 km)",
                "km": round(trip_km, 2),
                "avg_kwh100": round(avg, 2) if avg is not None else 0.0,
                "max_speed": round(spd, 1),
                "elev_up": 0,
                "elev_down": 0,
                "alt_min": round(alt, 1) if alt is not None else None,
                "alt_max": round(alt, 1) if alt is not None else None,
                "soc_start": round(soc, 1) if soc is not None else None,
                "soc_end": round(soc, 1) if soc is not None else None,
                "discharged_kwh": round(dis, 3) if dis is not None else None,
                "charged_kwh": round(chg, 3) if chg is not None else None,
                "odo_start": round(odo, 1) if odo is not None else None,
                "odo_end": round(odo, 1) if odo is not None else None,
                "start_str": start_str,
                "end_str": start_str,
                "points": [],
                "_last_ts": ts,
                "_last_alt": alt,
            }
            self.trips.insert(0, new_trip)
            if len(self.trips) > MAX_STORED_TRIPS:
                self.trips = self.trips[:MAX_STORED_TRIPS]
            cur = new_trip
            if not self.selected_trip_id or self.selected_trip_id == (
                self.trips[1]["id"] if len(self.trips) > 1 else ""
            ):
                self.selected_trip_id = trip_id

        assert cur is not None
        cur["km"] = round(max(float(cur.get("km", 0.0)), trip_km), 2)
        if avg is not None:
            cur["avg_kwh100"] = round(avg, 2)
        cur["max_speed"] = round(max(float(cur.get("max_speed", 0.0)), spd), 1)
        if soc is not None:
            if cur.get("soc_start") is None:
                cur["soc_start"] = round(soc, 1)
            cur["soc_end"] = round(soc, 1)
        if dis is not None:
            cur["discharged_kwh"] = round(dis, 3)
        if chg is not None:
            cur["charged_kwh"] = round(chg, 3)
        if odo is not None:
            if cur.get("odo_start") is None:
                cur["odo_start"] = round(odo, 1)
            cur["odo_end"] = round(odo, 1)
        if alt is not None:
            prev_alt = _to_float(cur.get("_last_alt"))
            if prev_alt is not None:
                diff = alt - prev_alt
                if diff > 1.0:
                    cur["elev_up"] = int(round(cur.get("elev_up", 0) + diff))
                elif diff < -1.0:
                    cur["elev_down"] = int(round(cur.get("elev_down", 0) - diff))
            cur["_last_alt"] = alt
            if cur.get("alt_min") is None or alt < float(cur["alt_min"]):
                cur["alt_min"] = round(alt, 1)
            if cur.get("alt_max") is None or alt > float(cur["alt_max"]):
                cur["alt_max"] = round(alt, 1)

        cur["end_str"] = _fmt_ts(ts)
        cur["_last_ts"] = max(int(cur.get("_last_ts", ts)), ts)
        cur["label"] = f"{cur['start_str']} ({cur['km']:.2f} km)"

        pts: list[list[Any]] = cur.setdefault("points", [])
        if not pts or abs(trip_km - float(pts[-1][0])) >= 0.015 or (ts - int(pts[-1][5])) >= 10:
            pts.append(
                [
                    round(trip_km, 2),
                    round(inst, 2) if inst is not None else None,
                    round(avg, 2) if avg is not None else None,
                    round(spd, 1),
                    round(pwr, 2),
                    ts,
                    round(alt, 1) if alt is not None else None,
                ]
            )
            if len(pts) > MAX_TRIP_POINTS:
                del pts[: len(pts) - MAX_TRIP_POINTS]

    async def async_ingest_record(self, payload: dict[str, Any]) -> None:
        """Ingest a single telemetry JSON record."""
        self._apply_record(payload)
        await self._async_save()
        self._notify()

    async def async_ingest_batch(self, records: list[dict[str, Any]]) -> None:
        """Ingest multiple telemetry records sorted chronologically."""
        ordered = sorted(
            records,
            key=lambda r: _to_int(r.get("gpsTs")) or 0,
        )
        for rec in ordered:
            self._apply_record(rec)
        await self._async_save()
        self._notify()

    def get_trip_labels(self) -> list[str]:
        """Return display labels for stored trips."""
        return [str(t.get("label", t.get("id", ""))) for t in self.trips]

    def get_selected_trip(self) -> dict[str, Any] | None:
        """Return currently selected trip dict."""
        for trip in self.trips:
            if trip.get("id") == self.selected_trip_id:
                return trip
        return self.trips[0] if self.trips else None

    def select_trip(self, label_or_id: str) -> None:
        """Select a trip by its label or ID."""
        for trip in self.trips:
            if trip.get("label") == label_or_id or trip.get("id") == label_or_id:
                self.selected_trip_id = str(trip["id"])
                self.hass.async_create_task(self._async_save())
                self._notify()
                return

    def clear_dtc(self) -> None:
        """Clear stored DTC codes for the vehicle."""
        self.dtc_count = 0
        self.dtc_codes = "OK (0)"
        self.hass.async_create_task(self._async_save())
        self._notify()

    def build_route_useky(self) -> list[Any]:
        """Return route segments in [[0, 1, [[lon, lat], ...]]] format."""
        if len(self.route_points) < 2:
            return []
        segments: list[list[list[float]]] = []
        cur: list[list[float]] = []
        prev_ts = 0
        for pt in self.route_points:
            lat, lon, ts = float(pt[0]), float(pt[1]), int(pt[2])
            if cur and ts - prev_ts > TRIP_SPLIT_GAP_S:
                if len(cur) >= 2:
                    segments.append(cur)
                cur = []
            cur.append([lon, lat])
            prev_ts = ts
        if len(cur) >= 2:
            segments.append(cur)
        return [[0, 1, seg] for seg in segments]
