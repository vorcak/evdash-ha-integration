"""Binary sensor entities for evDash Kia/Hyundai."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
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
    """Set up evDash Kia/Hyundai binary sensors."""
    car_id = entry.data[CONF_CAR_ID]
    store: EvDashVehicleStore = hass.data[DOMAIN]["vehicles"][car_id]
    async_add_entities(
        [
            EvDashBinarySensor(
                store,
                "nabijeni",
                "Nabíjení",
                "chargingOn",
                BinarySensorDeviceClass.BATTERY_CHARGING,
            ),
            EvDashBinarySensor(
                store,
                "zapalovani",
                "Zapalování",
                "ignitionOn",
                BinarySensorDeviceClass.RUNNING,
            ),
        ]
    )


class EvDashBinarySensor(BinarySensorEntity):
    """Binary status sensor for an evDash Kia/Hyundai vehicle."""

    _attr_has_entity_name = False
    _attr_should_poll = False

    def __init__(
        self,
        store: EvDashVehicleStore,
        suffix: str,
        name: str,
        key: str,
        device_class: BinarySensorDeviceClass,
    ) -> None:
        self._store = store
        self._key = key
        self.entity_id = f"binary_sensor.evdash_{store.car_id}_{suffix}"
        self._attr_unique_id = f"{DOMAIN}_{store.car_id}_{suffix}"
        self._attr_name = f"evDash {store.car_name} {name}"
        self._attr_device_class = device_class
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, store.car_id)},
            name=f"evDash {store.car_name}",
            manufacturer="evDash Kia/Hyundai",
            model="M5Stack CoreS3 OBD2",
        )

    @property
    def is_on(self) -> bool | None:
        if self._key not in self._store.data:
            return None
        return bool(self._store.data[self._key])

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
