"""evDash Kia/Hyundai custom integration setup and webhook routing."""

from __future__ import annotations

import logging
import time
from typing import Any

from aiohttp import web

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import (
    CONF_CAR_ID,
    CONF_CAR_NAME,
    CONF_MAX_CELLS,
    CONF_OTA_MANIFEST_URL,
    CONF_VIN,
    CONF_WEBHOOK_BATCH,
    CONF_WEBHOOK_TELEMETRY,
    DEFAULT_MAX_CELLS,
    DEFAULT_OTA_MANIFEST_URL,
    DEFAULT_WEBHOOK_BATCH,
    DEFAULT_WEBHOOK_TELEMETRY,
    DOMAIN,
    PLATFORMS,
    SIGNAL_OTA_UPDATE,
)
from .coordinator import EvDashVehicleStore

_LOGGER = logging.getLogger(__name__)


def _ensure_domain_data(hass: HomeAssistant) -> dict[str, Any]:
    return hass.data.setdefault(
        DOMAIN,
        {
            "vehicles": {},          # car_id -> EvDashVehicleStore
            "webhooks": {},          # webhook_id -> set[car_id]
            "verify_created": False,
            "update_created": False,
            "ota_manifest_url": DEFAULT_OTA_MANIFEST_URL,
            "last_m5_vin": "",
            "last_m5_vin_ts": 0,
        },
    )


def _resolve_target_vehicle(
    vehicles: dict[str, EvDashVehicleStore],
    payload: dict[str, Any],
    last_m5_vin: str = "",
) -> EvDashVehicleStore | None:
    """Route incoming payload to the matching vehicle by VIN, M5 last VIN, car_id, or fallback."""
    if not vehicles:
        return None

    vin = str(payload.get("vin") or "").strip().upper()
    if vin:
        for store in vehicles.values():
            if store.vin and store.vin == vin:
                return store

    is_m5_rec = str(payload.get("deviceId") or "").strip() == "cores3-ha"
    if not vin and is_m5_rec:
        cand_vin = last_m5_vin.strip().upper()
        if cand_vin:
            for store in vehicles.values():
                if store.vin and store.vin == cand_vin:
                    return store
        best_store: EvDashVehicleStore | None = None
        best_ts = 0
        for store in vehicles.values():
            if store.last_ts > best_ts:
                best_ts = store.last_ts
                best_store = store
        if best_store is not None:
            return best_store

    req_car = str(payload.get("carId") or payload.get("car_id") or "").strip().lower()
    if req_car and req_car in vehicles:
        return vehicles[req_car]

    if len(vehicles) == 1:
        return next(iter(vehicles.values()))

    # Fallback to first configured vehicle without a pinned VIN
    for store in vehicles.values():
        if not store.vin:
            return store

    return None


def _apply_m5_vin_tracking(
    data: dict[str, Any],
    rec: dict[str, Any],
    store: EvDashVehicleStore,
) -> dict[str, Any]:
    """Track explicit M5 VINs and backfill missing VIN strictly for M5 records."""
    if str(rec.get("deviceId") or "").strip() != "cores3-ha":
        return rec
    raw_vin = str(rec.get("vin") or "").strip().upper()
    if raw_vin:
        if not rec.get("vinCached"):
            data["last_m5_vin"] = raw_vin
            data["last_m5_vin_ts"] = int(time.time())
        return rec
    if store.vin:
        patched = dict(rec)
        patched["vin"] = store.vin
        patched["vinCached"] = True
        return patched
    return rec


def _make_telemetry_handler(hass: HomeAssistant):
    async def _handle_telemetry(
        hass_arg: HomeAssistant, webhook_id: str, request: web.Request
    ) -> web.Response:
        try:
            payload = await request.json()
        except Exception:  # noqa: BLE001
            return web.json_response(
                {"status": "error", "message": "Invalid JSON"}, status=400
            )
        if not isinstance(payload, dict):
            return web.json_response(
                {"status": "error", "message": "Expected JSON object"}, status=400
            )

        data = _ensure_domain_data(hass)
        store = _resolve_target_vehicle(
            data["vehicles"], payload, str(data.get("last_m5_vin") or "")
        )
        if store is None:
            _LOGGER.debug(
                "evDash webhook %s received telemetry with unmatched VIN=%s",
                webhook_id,
                payload.get("vin"),
            )
            return web.json_response(
                {"status": "ignored", "reason": "no_matching_vehicle"}, status=200
            )

        payload = _apply_m5_vin_tracking(data, payload, store)
        await store.async_ingest_record(payload)
        return web.json_response({"status": "ok", "car_id": store.car_id}, status=200)

    return _handle_telemetry


def _make_batch_handler(hass: HomeAssistant):
    async def _handle_batch(
        hass_arg: HomeAssistant, webhook_id: str, request: web.Request
    ) -> web.Response:
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            return web.json_response(
                {"status": "error", "message": "Invalid JSON"}, status=400
            )

        if isinstance(body, dict) and isinstance(body.get("batch"), list):
            records = [r for r in body["batch"] if isinstance(r, dict)]
        elif isinstance(body, list):
            records = [r for r in body if isinstance(r, dict)]
        else:
            return web.json_response(
                {"status": "error", "message": "Expected {batch: [...]} or JSON array"},
                status=400,
            )

        data = _ensure_domain_data(hass)
        grouped: dict[str, list[dict[str, Any]]] = {}
        ordered_records = sorted(
            records,
            key=lambda r: int(r["gpsTs"]) if isinstance(r.get("gpsTs"), (int, float)) else 0,
        )
        for rec in ordered_records:
            store = _resolve_target_vehicle(
                data["vehicles"], rec, str(data.get("last_m5_vin") or "")
            )
            if store is not None:
                rec = _apply_m5_vin_tracking(data, rec, store)
                grouped.setdefault(store.car_id, []).append(rec)

        processed = 0
        for car_id, recs in grouped.items():
            await data["vehicles"][car_id].async_ingest_batch(recs)
            processed += len(recs)

        return web.json_response(
            {"status": "ok", "count": processed, "webhook": webhook_id}, status=200
        )

    return _handle_batch


def _register_webhook(
    hass: HomeAssistant, webhook_id: str, car_id: str, is_batch: bool
) -> None:
    data = _ensure_domain_data(hass)
    wh_map: dict[str, set[str]] = data["webhooks"]
    if webhook_id not in wh_map:
        handler = _make_batch_handler(hass) if is_batch else _make_telemetry_handler(hass)
        webhook.async_register(
            hass,
            DOMAIN,
            f"evDash Kia/Hyundai ({'batch' if is_batch else 'telemetry'})",
            webhook_id,
            handler,
            local_only=False,
            allowed_methods=["POST"],
        )
        wh_map[webhook_id] = set()
        _LOGGER.info("Registered evDash Kia/Hyundai webhook: /api/webhook/%s", webhook_id)
    wh_map[webhook_id].add(car_id)


def _unregister_webhook_ref(hass: HomeAssistant, webhook_id: str, car_id: str) -> None:
    data = _ensure_domain_data(hass)
    wh_map: dict[str, set[str]] = data["webhooks"]
    refs = wh_map.get(webhook_id)
    if not refs:
        return
    refs.discard(car_id)
    if not refs:
        webhook.async_unregister(hass, webhook_id)
        wh_map.pop(webhook_id, None)
        _LOGGER.info("Unregistered evDash Kia/Hyundai webhook: /api/webhook/%s", webhook_id)


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    data = _ensure_domain_data(hass)
    car_id = entry.data[CONF_CAR_ID]
    store: EvDashVehicleStore | None = data["vehicles"].get(car_id)
    if store is not None:
        store.update_config(
            entry.options.get(CONF_CAR_NAME, entry.data.get(CONF_CAR_NAME, car_id)),
            entry.options.get(CONF_VIN, entry.data.get(CONF_VIN, "")),
            int(
                entry.options.get(
                    CONF_MAX_CELLS, entry.data.get(CONF_MAX_CELLS, DEFAULT_MAX_CELLS)
                )
            ),
        )
    ota_url = (
        entry.options.get(
            CONF_OTA_MANIFEST_URL,
            entry.data.get(CONF_OTA_MANIFEST_URL, DEFAULT_OTA_MANIFEST_URL),
        ).strip()
        or DEFAULT_OTA_MANIFEST_URL
    )
    data["ota_manifest_url"] = ota_url
    async_dispatcher_send(hass, SIGNAL_OTA_UPDATE)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up an evDash Kia/Hyundai vehicle from a config entry."""
    data = _ensure_domain_data(hass)
    car_id = entry.data[CONF_CAR_ID]
    car_name = entry.options.get(CONF_CAR_NAME, entry.data.get(CONF_CAR_NAME, car_id))
    vin = entry.options.get(CONF_VIN, entry.data.get(CONF_VIN, ""))
    max_cells = int(
        entry.options.get(
            CONF_MAX_CELLS, entry.data.get(CONF_MAX_CELLS, DEFAULT_MAX_CELLS)
        )
    )
    wh_tel = entry.data.get(CONF_WEBHOOK_TELEMETRY, DEFAULT_WEBHOOK_TELEMETRY)
    wh_batch = entry.data.get(CONF_WEBHOOK_BATCH, DEFAULT_WEBHOOK_BATCH)
    ota_url = (
        entry.options.get(
            CONF_OTA_MANIFEST_URL,
            entry.data.get(CONF_OTA_MANIFEST_URL, DEFAULT_OTA_MANIFEST_URL),
        ).strip()
        or DEFAULT_OTA_MANIFEST_URL
    )
    data["ota_manifest_url"] = ota_url

    store = EvDashVehicleStore(hass, car_id, car_name, vin, max_cells)
    await store.async_load()
    data["vehicles"][car_id] = store

    _register_webhook(hass, wh_tel, car_id, is_batch=False)
    _register_webhook(hass, wh_batch, car_id, is_batch=True)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an evDash Kia/Hyundai vehicle config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        data = _ensure_domain_data(hass)
        car_id = entry.data[CONF_CAR_ID]
        data["vehicles"].pop(car_id, None)
        wh_tel = entry.data.get(CONF_WEBHOOK_TELEMETRY, DEFAULT_WEBHOOK_TELEMETRY)
        wh_batch = entry.data.get(CONF_WEBHOOK_BATCH, DEFAULT_WEBHOOK_BATCH)
        _unregister_webhook_ref(hass, wh_tel, car_id)
        _unregister_webhook_ref(hass, wh_batch, car_id)
        if not data["vehicles"]:
            data["verify_created"] = False
            data["update_created"] = False
    return unload_ok
