"""Device tracker entity for evDash Kia/Hyundai."""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import SourceType, TrackerEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_CAR_ID, DOMAIN, SIGNAL_VEHICLE_UPDATE
from .coordinator import EvDashVehicleStore


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up evDash Kia/Hyundai GPS device tracker."""
    car_id = entry.data[CONF_CAR_ID]
    store: EvDashVehicleStore = hass.data[DOMAIN]["vehicles"][car_id]
    async_add_entities([EvDashDeviceTracker(store)])


class EvDashDeviceTracker(TrackerEntity):
    """GPS tracker for an evDash Kia/Hyundai vehicle."""

    _attr_has_entity_name = False
    _attr_should_poll = False
    _attr_icon = "mdi:car"

    def __init__(self, store: EvDashVehicleStore) -> None:
        self._store = store
        self.entity_id = f"device_tracker.evdash_{store.car_id}_car"
        self._attr_unique_id = f"{DOMAIN}_{store.car_id}_car"
        self._attr_name = f"evDash {store.car_name}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, store.car_id)},
            name=f"evDash {store.car_name}",
            manufacturer="evDash Kia/Hyundai",
            model="M5Stack CoreS3 OBD2",
        )

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def latitude(self) -> float | None:
        return self._store.lat

    @property
    def longitude(self) -> float | None:
        return self._store.lon

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "altitude": self._store.alt,
            "speed_kmh": self._store.speed_kmh,
            "satellites": self._store.sats,
            "wifi_ssid": self._store.wifi_ssid,
        }

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_VEHICLE_UPDATE.format(self._store.car_id),
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
