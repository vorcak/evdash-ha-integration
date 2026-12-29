"""Constants for the evDash Kia/Hyundai custom integration."""

DOMAIN = "evdash_ha"
PLATFORMS = ["sensor", "binary_sensor", "device_tracker", "select", "button", "update"]

DEFAULT_WEBHOOK_TELEMETRY = "evdash_telemetry"
DEFAULT_WEBHOOK_BATCH = "evdash_batch"
DEFAULT_MAX_CELLS = 152
DEFAULT_OTA_MANIFEST_URL = (
    "https://raw.githubusercontent.com/vorcak/evdash-ha-integration/main/firmware/version.json"
)

CONF_CAR_ID = "car_id"
CONF_CAR_NAME = "car_name"
CONF_VIN = "vin"
CONF_MAX_CELLS = "max_cells"
CONF_WEBHOOK_TELEMETRY = "webhook_telemetry"
CONF_WEBHOOK_BATCH = "webhook_batch"
CONF_OTA_MANIFEST_URL = "ota_manifest_url"

SIGNAL_VEHICLE_UPDATE = "evdash_ha_vehicle_update_{}"
SIGNAL_VERIFY_UPDATE = "evdash_ha_verify_update"
SIGNAL_OTA_UPDATE = "evdash_ha_ota_update"

MAX_STORED_TRIPS = 30
MAX_TRIP_POINTS = 1500
MAX_ROUTE_POINTS = 2000
TRIP_SPLIT_GAP_S = 25 * 60
MIN_ROUTE_MOVE_M = 15.0
STORAGE_VERSION = 1
