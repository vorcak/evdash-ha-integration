"""Sensor entities for evDash Kia/Hyundai."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfLength,
    UnitOfPower,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_CAR_ID,
    DOMAIN,
    SIGNAL_VEHICLE_UPDATE,
    SIGNAL_VERIFY_UPDATE,
)
from .coordinator import EvDashVehicleStore


@dataclass(frozen=True)
class EvDashSensorDef:
    suffix: str
    name: str
    key: str
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT
    icon: str | None = None
    attrs_fn: Callable[[EvDashVehicleStore], dict[str, Any]] | None = None


SENSORS: tuple[EvDashSensorDef, ...] = (
    EvDashSensorDef("soc", "SoC", "socPerc", PERCENTAGE, SensorDeviceClass.BATTERY),
    EvDashSensorDef("soh", "SoH", "sohPerc", PERCENTAGE, None, icon="mdi:battery-heart-variant"),
    EvDashSensorDef("vykon_baterie", "Výkon baterie", "batPowerKw", UnitOfPower.KILO_WATT, SensorDeviceClass.POWER),
    EvDashSensorDef("proud_baterie", "Proud baterie", "batPowerAmp", UnitOfElectricCurrent.AMPERE, SensorDeviceClass.CURRENT),
    EvDashSensorDef("napeti_baterie", "Napětí baterie", "batVoltage", UnitOfElectricPotential.VOLT, SensorDeviceClass.VOLTAGE),
    EvDashSensorDef("rozdil_clanku", "Rozdíl článků", "cellDiffMv", "mV", None, icon="mdi:battery-alert"),
    EvDashSensorDef("clanek_min_v", "Článek min", "batCellMinV", UnitOfElectricPotential.VOLT, SensorDeviceClass.VOLTAGE),
    EvDashSensorDef("clanek_max_v", "Článek max", "batCellMaxV", UnitOfElectricPotential.VOLT, SensorDeviceClass.VOLTAGE),
    EvDashSensorDef(
        "clanky_baterie",
        "Články baterie",
        "cellCount",
        "článků",
        None,
        None,
        "mdi:car-battery",
        lambda s: {
            "cells": s.data.get("cells", []),
            "cell_count": s.data.get("cellCount", 0),
            "mod_temps": s.data.get("modTemps", []),
            "min_v": s.data.get("batCellMinV"),
            "max_v": s.data.get("batCellMaxV"),
            "diff_mv": s.data.get("cellDiffMv"),
        },
    ),
    EvDashSensorDef("okamzita_spotreba", "Okamžitá spotřeba", "batPowerKwh100", "kWh/100km", None, icon="mdi:lightning-bolt"),
    EvDashSensorDef("prumerna_spotreba_cesty", "Průměrná spotřeba cesty", "avgTripKwh100", "kWh/100km", None, icon="mdi:chart-line"),
    EvDashSensorDef("ujeta_vzdalenost_cesty", "Ujetá vzdálenost cesty", "tripKm", UnitOfLength.KILOMETERS, SensorDeviceClass.DISTANCE),
    EvDashSensorDef("rychlost", "Rychlost", "speedKmh", UnitOfSpeed.KILOMETERS_PER_HOUR, SensorDeviceClass.SPEED),
    EvDashSensorDef("zarazeno", "Zařazeno", "gear", None, None, None, "mdi:car-shift-pattern"),
    EvDashSensorDef("teplota_baterie_max", "Teplota baterie max", "batMaxC", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("teplota_baterie_min", "Teplota baterie min", "batMinC", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("ohrev_baterie", "Ohřev baterie", "batHeaterC", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("vstupni_voda_baterie", "Vstupní voda baterie", "batInletC", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("ventilator_baterie", "Ventilátor baterie", "batFanStatus", None, None, icon="mdi:fan"),
    EvDashSensorDef("napeti_12v", "Napětí 12V", "auxVoltage", UnitOfElectricPotential.VOLT, SensorDeviceClass.VOLTAGE),
    EvDashSensorDef("12v_soc", "12V SoC", "auxPerc", PERCENTAGE, SensorDeviceClass.BATTERY),
    EvDashSensorDef("12v_proud", "12V proud", "auxAmp", UnitOfElectricCurrent.AMPERE, SensorDeviceClass.CURRENT),
    EvDashSensorDef("vnitrni_teplota", "Vnitřní teplota", "indoorTemp", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("venkovni_teplota", "Venkovní teplota", "extTemp", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("gps_vyska", "GPS výška", "gpsAlt", UnitOfLength.METERS, SensorDeviceClass.DISTANCE),
    EvDashSensorDef("gps_satelity", "GPS satelity", "gpsSat", None, None, icon="mdi:satellite-variant"),
    EvDashSensorDef("odometr", "Odometr", "odoKm", UnitOfLength.KILOMETERS, SensorDeviceClass.DISTANCE, SensorStateClass.TOTAL_INCREASING),
    EvDashSensorDef("pneu_pl_tlak", "Pneu PL tlak", "tireFL_bar", UnitOfPressure.BAR, SensorDeviceClass.PRESSURE),
    EvDashSensorDef("pneu_pp_tlak", "Pneu PP tlak", "tireFR_bar", UnitOfPressure.BAR, SensorDeviceClass.PRESSURE),
    EvDashSensorDef("pneu_zl_tlak", "Pneu ZL tlak", "tireRL_bar", UnitOfPressure.BAR, SensorDeviceClass.PRESSURE),
    EvDashSensorDef("pneu_zp_tlak", "Pneu ZP tlak", "tireRR_bar", UnitOfPressure.BAR, SensorDeviceClass.PRESSURE),
    EvDashSensorDef("pneu_pl_teplota", "Pneu PL teplota", "tireFL_C", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("pneu_pp_teplota", "Pneu PP teplota", "tireFR_C", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("pneu_zl_teplota", "Pneu ZL teplota", "tireRL_C", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("pneu_zp_teplota", "Pneu ZP teplota", "tireRR_C", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE),
    EvDashSensorDef("max_vykon", "Max výkon", "availDischargeKw", UnitOfPower.KILO_WATT, SensorDeviceClass.POWER),
    EvDashSensorDef("max_rekuperace", "Max rekuperace", "availChargeKw", UnitOfPower.KILO_WATT, SensorDeviceClass.POWER),
    EvDashSensorDef("otacky_motor_1", "Otáčky motor 1", "motor1Rpm", "rpm", None, icon="mdi:engine"),
    EvDashSensorDef("otacky_motor_2", "Otáčky motor 2", "motor2Rpm", "rpm", None, icon="mdi:engine"),
    EvDashSensorDef("celkem_nabito", "Celkem nabito", "cumulativeEnergyChargedKWh", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    EvDashSensorDef("celkem_vybito", "Celkem vybito", "cumulativeEnergyDischargedKWh", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    EvDashSensorDef("spotrebovana_energie_cesty", "Spotřebovaná energie cesty", "tripDischargedKWh", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY),
    EvDashSensorDef("rekuperovana_energie_cesty", "Rekuperovaná energie cesty", "tripChargedKWh", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY),
)


def _device_info(store: EvDashVehicleStore) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, store.car_id)},
        name=f"evDash {store.car_name}",
        manufacturer="evDash Kia/Hyundai",
        model="M5Stack CoreS3 OBD2",
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up evDash Kia/Hyundai sensors for a vehicle."""
    data = hass.data[DOMAIN]
    car_id = entry.data[CONF_CAR_ID]
    store: EvDashVehicleStore = data["vehicles"][car_id]

    entities: list[SensorEntity] = [EvDashSensor(store, sdef) for sdef in SENSORS]
    entities.append(EvDashDtcSensor(store))
    entities.append(EvDashRouteSensor(store))
    entities.append(EvDashSelectedTripSensor(store))

    if not data.get("verify_created"):
        data["verify_created"] = True
        entities.append(EvDashSyncVerifySensor(hass))

    async_add_entities(entities)


class EvDashSensor(SensorEntity):
    """Telemetry sensor for an evDash Kia/Hyundai vehicle."""

    _attr_has_entity_name = False
    _attr_should_poll = False

    def __init__(self, store: EvDashVehicleStore, sdef: EvDashSensorDef) -> None:
        self._store = store
        self._def = sdef
        self.entity_id = f"sensor.evdash_{store.car_id}_{sdef.suffix}"
        self._attr_unique_id = f"{DOMAIN}_{store.car_id}_{sdef.suffix}"
        self._attr_name = f"evDash {store.car_name} {sdef.name}"
        self._attr_native_unit_of_measurement = sdef.unit
        self._attr_device_class = sdef.device_class
        self._attr_state_class = sdef.state_class
        self._attr_icon = sdef.icon
        self._attr_device_info = _device_info(store)

    @property
    def native_value(self) -> Any:
        return self._store.data.get(self._def.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self._def.attrs_fn is None:
            return None
        return self._def.attrs_fn(self._store)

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


class EvDashDtcSensor(SensorEntity):
    """DTC diagnostic trouble code sensor."""

    _attr_has_entity_name = False
    _attr_should_poll = False
    _attr_icon = "mdi:car-wrench"

    def __init__(self, store: EvDashVehicleStore) -> None:
        self._store = store
        self.entity_id = f"sensor.evdash_{store.car_id}_dtc_zaznam"
        self._attr_unique_id = f"{DOMAIN}_{store.car_id}_dtc_zaznam"
        self._attr_name = f"evDash {store.car_name} DTC záznam"
        self._attr_device_info = _device_info(store)

    @property
    def native_value(self) -> str:
        return self._store.dtc_codes

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"dtc_count": self._store.dtc_count}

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


class EvDashRouteSensor(SensorEntity):
    """Daily route sensor compatible with evdash_android MapScreen."""

    _attr_has_entity_name = False
    _attr_should_poll = False
    _attr_native_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_icon = "mdi:map-marker-path"

    def __init__(self, store: EvDashVehicleStore) -> None:
        self._store = store
        self.entity_id = f"sensor.trasa_evdash_{store.car_id}"
        self._attr_unique_id = f"{DOMAIN}_{store.car_id}_trasa"
        self._attr_name = f"Trasa evDash {store.car_name}"
        self._attr_device_info = _device_info(store)

    @property
    def native_value(self) -> float:
        return round(self._store.route_km, 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "day": self._store.route_day,
            "useky": self._store.build_route_useky(),
            "body": self._store.route_points,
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


class EvDashSelectedTripSensor(SensorEntity):
    """Selected trip detail sensor compatible with HaParsers.parseTripDetails."""

    _attr_has_entity_name = False
    _attr_should_poll = False
    _attr_native_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_icon = "mdi:road-variant"

    def __init__(self, store: EvDashVehicleStore) -> None:
        self._store = store
        self.entity_id = f"sensor.{store.car_id}_vybrana_jazda"
        self._attr_unique_id = f"{DOMAIN}_{store.car_id}_vybrana_jazda_sensor"
        self._attr_name = f"{store.car_name} vybraná jízda"
        self._attr_device_info = _device_info(store)

    @property
    def native_value(self) -> float | None:
        trip = self._store.get_selected_trip()
        if trip is None:
            return None
        return round(float(trip.get("km", 0.0)), 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        trip = self._store.get_selected_trip()
        if trip is None:
            return {"points": []}
        return {
            k: v for k, v in trip.items() if not k.startswith("_")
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


class EvDashSyncVerifySensor(SensorEntity):
    """Global verification sensor checked by M5Stack CoreS3 before pruning SD backups."""

    _attr_has_entity_name = False
    _attr_should_poll = False
    _attr_icon = "mdi:check-decagram"

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.entity_id = "sensor.evdash_sync_verify"
        self._attr_unique_id = f"{DOMAIN}_sync_verify"
        self._attr_name = "evDash Sync Verify"

    @property
    def native_value(self) -> str:
        vehicles: dict[str, EvDashVehicleStore] = self.hass.data.get(DOMAIN, {}).get(
            "vehicles", {}
        )
        return "ok" if any(v.sync_ok for v in vehicles.values()) else "waiting"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        domain_data: dict[str, Any] = self.hass.data.get(DOMAIN, {})
        vehicles: dict[str, EvDashVehicleStore] = domain_data.get("vehicles", {})
        attrs: dict[str, Any] = {}
        max_ts = 0
        latest_vin = ""
        for car_id, store in vehicles.items():
            attrs[f"{car_id}_ok"] = store.sync_ok
            attrs[f"{car_id}_ts"] = store.last_ts
            attrs[f"{car_id}_km"] = round(store.last_km, 2)
            if store.last_ts > max_ts:
                max_ts = store.last_ts
                if store.vin:
                    latest_vin = store.vin
        attrs["last_vin"] = str(domain_data.get("last_m5_vin") or latest_vin)
        attrs["max_ts"] = max_ts
        attrs["updated_ts"] = int(time.time())
        return attrs

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_VERIFY_UPDATE,
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
