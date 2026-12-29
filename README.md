# evDash Kia/Hyundai — Home Assistant Custom Integration

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.6%2B-blue.svg)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

🇨🇿 **Čeština** | 🇬🇧 [English](README.en.md)

Vlastní (HACS-kompatibilní) integrace pro **Home Assistant**, která přijímá živou OBD2 a GPS telemetrii z **M5Stack CoreS3** (a volitelně přes BLE bridge z Android aplikace **evDash Kia/Hyundai / Android Auto**) přímo přes lokální webhooky — **bez cloudu, bez registrace, s podporou více vozidel přes VIN**.

---

## Ukázky z Home Assistantu (Kia EV9c)

### Hlavní přehled vozu, nabíjení a teploty
![Přehled vozu EV9c v Home Assistantu](docs/screenshots/ev9c-overview.png)

### Živá OBD2 telemetrie (M5Stack + vLinker)
![Live OBD2 senzory EV9c](docs/screenshots/ev9c-live-obd2.png)

### Napětí všech 152 článků a teploty modulů
![Články baterie EV9c](docs/screenshots/ev9c-cells.png)

### Průběh jízdy (spotřeba, rychlost, výškový profil)
![Graf průběhu jízdy EV9c](docs/screenshots/ev9c-trip-chart.png)

---

## Android aplikace evDash Kia/Hyundai & Android Auto

![Android aplikace evDash Kia/Hyundai](docs/screenshots/android-app-cz.png)

- **Stažení (Google Play – Interní testování):** https://play.google.com/apps/internaltest/4700700751167789477
  *(Aplikace je aktuálně v režimu **Interního testování** na Google Play. Chceš-li přidat svůj Google účet mezi testery, otevři prosím [Issue na GitHubu](https://github.com/vorcak/evdash-ha-integration/issues).)*
- **Plná podpora Android Auto:** instalace přímo z Google Play automaticky aktivuje zobrazení v autě bez nutnosti zapínat vývojářský režim.
- **Hlavní funkce:**
  - Přímé OAuth2 přihlášení do Home Assistantu a živé aktualizace přes WebSocket
  - Přímý příjem živých dat z **M5Stack CoreS3** přes **BLE** a lokální **Wi-Fi UDP** (i bez dostupného HA)
  - **BLE→HA bridge** přes mobilní data (4G/5G) z telefonu i přímo z **Android Auto** (automatický WireGuard VPN tunel, offline fronta s opakovaným odesláním a indikátor `M5→HA`)
  - Vestavěný per-app **WireGuard VPN** tunel pro bezpečný přístup k domácímu HA odkudkoliv
  - Přehled více aut (`EV9b`, `EV9c`, `EV6`), graf všech článků + Δ mV (bez 0V článků), 20m grafy jízd s odečtem rekuperace, mapa na OpenStreetMap a ovládání zámku/klimatizace/nabíjení

---

## Co integrace umí

- **Lokální Push webhooky (bez cloudu):**
  - `POST /api/webhook/evdash_telemetry` — příjem jednotlivých živých záznamů
  - `POST /api/webhook/evdash_batch` — příjem dávky uložených offline záznamů (`{"batch": [...]}`)
- **Podpora více vozidel (Multi-Car):** automatické rozřazení příchozích dat podle **VIN** (případně `carId`), včetně striktního **M5-only `last_vin` fallbacku** (`deviceId == "cores3-ha"`), který dočasně použije poslední známé M5 VIN, pokud se z OBD nenačte.
- **45+ entit pro každé vozidlo:** SoC, SoH, HV napětí/proud/výkon, **všechny články baterie + rozdíl v mV** (0V články se nepublikují), teploty modulů a ohřevu, 12V baterie, TPMS tlaky a teploty všech 4 kol, spotřeba s odečtem rekuperace, dojezd/odometr, otáčky motorů, celková energie, nabíjení/zapalování, DTC chyby + tlačítko pro vymazání.
- **Trasy a 20m grafy jízd:** automatické ukládání denní trasy (`sensor.trasa_evdash_<id>`) i posledních 30 jízd s 20m vzorky (`sensor.<id>_vybrana_jazda` + `select.<id>_vybrana_jazda`), připraveno přímo pro mobilní aplikaci **evDash Kia/Hyundai** i Lovelace dashboard.
- **Ověření synchronizace pro M5Stack SD zálohu:** globální senzor `sensor.evdash_sync_verify` (včetně atributu `last_vin`), který firmware kontroluje před bezpečným promazáním odeslané SD fronty.
- **Perzistence přes restart HA:** jízdy i poslední telemetrie se ukládají do `.storage`.

---

## Potřebný hardware

Pro sběr živé telemetrie a GPS dat z auta do Home Assistantu potřebuješ:

| Komponenta | Doporučený model | Poznámka |
| --- | --- | --- |
| **Řídicí jednotka s displejem** | **M5Stack CoreS3** *(ESP32-S3)* | 2" dotykový displej, Wi-Fi 2,4 GHz, BLE 5.0, slot na microSD |
| **GPS modul** | **M5Stack GPS Unit v2.1 (ATGM336H-6N)** | Připojení přes Grove kabel do **Port C (UART)** — firmware automaticky detekuje piny (`17/18` nebo `43/44`) i rychlost (`9600 / 38400 / 115200`) |
| **OBD2 adaptér (BLE)** | **vLinker MC+ BLE**, **vLinker FD+ BLE** nebo **Vgate iCar Pro BLE 4.0** | Podporované GATT profily: `18F0`, `E781`, `FFF0` + generický fallback |
| **microSD karta** *(doporučeno)* | 4–32 GB, naformátovaná na **FAT32** | Offline fronta při výpadku Wi-Fi, 24h ověřená záloha a CSV log jízd |
| **Napájení v autě** | USB-C adaptér (5 V / 1–2 A) | Trvalé nebo spínané napájení podle preferencí |
| **Android telefon** *(volitelně)* | Aplikace **evDash Kia/Hyundai** | Živý BLE/UDP náhled, Android Auto, BLE→HA bridge přes mobilní data |

> **Důležité:** ESP32-S3 podporuje pouze **Bluetooth Low Energy (BLE 4.0 / 5.0)**. Staré levné adaptéry **ELM327 s Bluetooth Classic (BT 2.0/3.0)** nebudou s M5Stack CoreS3 fungovat.

### Zapojení
1. **OBD2 adaptér** zasuň do diagnostické zásuvky vozu (OBD-II).
2. **M5Stack GPS Unit v2.1** připoj dodaným Grove kabelem do portu **Port C** na M5Stack CoreS3 *(napájení externího portu zapíná firmware automaticky)*.
3. **microSD kartu (FAT32)** vlož do slotu v M5Stack CoreS3.
4. **M5Stack CoreS3** napájej přes USB-C v autě (při prvním spuštění se spáruje s nejbližším BLE OBD2 adaptérem; ruční přepárování je na 3. obrazovce tlačítkem **Pair OBD**).

---

## Instalace

### Možnost 1: HACS (doporučeno)

1. Otevři **HACS** v Home Assistantu.
2. Klikni vpravo nahoře na **⋮ → Vlastní repozitáře (Custom repositories)**.
3. Vlož URL tohoto repozitáře:
   ```text
   https://github.com/vorcak/evdash-ha-integration
   ```
4. Vyber kategorii **Integrace (Integration)** a klikni na **Přidat**.
5. Najdi **evDash Kia/Hyundai**, klikni na **Stáhnout (Download)** a **restartuj Home Assistant**.

### Možnost 2: Ruční instalace

1. Zkopíruj složku `custom_components/evdash_ha` do `/config/custom_components/evdash_ha` ve svém Home Assistantu.
2. Restartuj Home Assistant.

---

## Nastavení vozidla v Home Assistantu

1. Přejdi do **Nastavení → Zařízení a služby → Přidat integraci**.
2. Vyhledej **evDash Kia/Hyundai**.
3. Vyplň údaje:
   - **Název vozidla:** např. `Kia EV9`
   - **ID vozidla:** malá písmena/číslice/podtržítko, např. `ev9` *(vytvoří entity `sensor.evdash_ev9_*`)*
   - **VIN vozidla (volitelné):** pokud máš jedno auto, můžeš nechat prázdné; u více aut zadej 17znakový VIN každého vozu
   - **Maximální počet článků:** např. `152` (Kia EV9) nebo `192` (Kia EV6)
   - **Webhook ID (živá telemetrie):** výchozí `evdash_telemetry`
   - **Webhook ID (dávkový přenos):** výchozí `evdash_batch`
4. Pro další vozidlo stačí přidat integraci znovu s jiným **ID vozidla** a jeho **VIN**.

---

## Napojení M5Stack CoreS3 (Wi-Fi Setup Portal & webhooky)

Veřejný firmware (od verze `2026.12.25-2`, build `109`) **neobsahuje žádná hardcoded hesla** — nastavuje se pohodlně bez kompilace a nastavení zůstane uložené v NVS paměti přes všechny budoucí OTA aktualizace:

### Způsob 1: Webový Wi-Fi Setup Portal (doporučeno)
1. Při prvním spuštění (nebo kdykoli stisknutím tlačítka **`WiFi Setup`** na 4. obrazovce) M5Stack vytvoří vlastní Wi-Fi síť **`evDash-M5-Setup`**.
2. Připoj se k ní z telefonu a otevři **`http://192.168.4.1`** *(u většiny telefonů se stránka otevře automaticky)*.
3. Vyplň až **3 Wi-Fi sítě** (domácí síť, hotspot v mobilu apod.), **URL svého Home Assistantu** (`http://<HA_IP>:8123`), volitelný **HA Bearer token** (pro ověření SD zálohy `sensor.evdash_sync_verify`) a případně **WireGuard VPN**.
4. Klikni na **Save & Reboot** — M5Stack vše uloží do NVS a restartuje se.

### Způsob 2: Soubor `/config.json` na microSD kartě
1. Zkopíruj šablonu [`firmware/config.example.json`](firmware/config.example.json) na microSD kartu (FAT32) jako `/config.json` a doplň své údaje.
2. Při startu M5Stack soubor automaticky načte a uloží do NVS.

### Používané endpointy
- `POST http://<HA_IP>:8123/api/webhook/evdash_telemetry`
- `POST http://<HA_IP>:8123/api/webhook/evdash_batch`
- `GET  http://<HA_IP>:8123/api/states/sensor.evdash_sync_verify`

### Rychlý test přes `curl`

```bash
curl -X POST "http://<HA_IP>:8123/api/webhook/evdash_telemetry" \
  -H "Content-Type: application/json" \
  -d '{
    "vin": "YOUR_VEHICLE_VIN",
    "socPerc": 78.5,
    "sohPerc": 99.2,
    "batPowerKw": -10.8,
    "batVoltage": 612.4,
    "batPowerAmp": -17.6,
    "batMinC": 21,
    "batMaxC": 23,
    "speedKmh": 0,
    "gear": "P/N",
    "odoKm": 12450,
    "tripKm": 14.25,
    "chargingOn": true,
    "ignitionOn": true,
    "batCellMinV": 4.02,
    "batCellMaxV": 4.04,
    "cells": "4.02,4.03,4.04,4.03,4.02,4.03,4.04,4.03",
    "tireFL_bar": 2.6,
    "tireFR_bar": 2.6,
    "tireRL_bar": 2.6,
    "tireRR_bar": 2.6
  }'
```

Očekávaná odpověď: `{"status": "ok", "car_id": "ev9"}`.

---

## Přehled vytvářených entit (pro `car_id = ev9`)

| Entita | Popis |
| --- | --- |
| `sensor.evdash_ev9_soc` | Stav nabití baterie (%) |
| `sensor.evdash_ev9_soh` | Zdraví baterie (%) |
| `sensor.evdash_ev9_vykon_baterie` | Výkon baterie (kW; záporný = nabíjení/rekuperace) |
| `sensor.evdash_ev9_proud_baterie` | Proud HV baterie (A) |
| `sensor.evdash_ev9_napeti_baterie` | Napětí HV baterie (V) |
| `sensor.evdash_ev9_rozdil_clanku` | Rozdíl mezi nejvyšším a nejnižším článkem (mV) |
| `sensor.evdash_ev9_clanky_baterie` | Počet článků + atributy `cells`, `mod_temps`, `min_v`, `max_v`, `diff_mv` |
| `sensor.evdash_ev9_clanek_min_v` / `_max_v` | Nejnižší / nejvyšší napětí článku (V) |
| `sensor.evdash_ev9_teplota_baterie_min` / `_max` | Min / max teplota baterie (°C) |
| `sensor.evdash_ev9_ohrev_baterie` / `_vstupni_voda_baterie` | Teplota ohřevu a vstupní vody baterie (°C) |
| `sensor.evdash_ev9_napeti_12v` / `_12v_soc` / `_12v_proud` | 12V pomocná baterie (V, %, A) |
| `sensor.evdash_ev9_okamzita_spotreba` / `_prumerna_spotreba_cesty` | Spotřeba (kWh/100 km) |
| `sensor.evdash_ev9_ujeta_vzdalenost_cesty` / `_odometr` | Trip (km) a odometr (km) |
| `sensor.evdash_ev9_rychlost` / `_zarazeno` | Rychlost (km/h) a směr (`P/N`, `D`, `R`) |
| `sensor.evdash_ev9_pneu_{pl,pp,zl,zp}_{tlak,teplota}` | TPMS tlaky (bar) a teploty (°C) všech 4 kol |
| `sensor.evdash_ev9_dtc_zaznam` | Aktivní DTC chyby (atribut `dtc_count`) |
| `button.evdash_ev9_vymazat_dtc` | Vymazání uložených DTC záznamů |
| `binary_sensor.evdash_ev9_nabijeni` | Aktivní nabíjení |
| `binary_sensor.evdash_ev9_zapalovani` | Aktivní zapalování / OBD spojení |
| `device_tracker.evdash_ev9_car` | GPS poloha vozidla (včetně `altitude`, `speed_kmh`, `satellites`) |
| `sensor.trasa_evdash_ev9` | Denní trasa (atributy `useky`, `body`) |
| `select.ev9_vybrana_jazda` | Výběr uložené jízdy (posledních 30 jízd) |
| `sensor.ev9_vybrana_jazda` | Detail vybrané jízdy včetně 20m vzorků `points` |
| `sensor.evdash_sync_verify` | Globální ověření synchronizace pro M5Stack SD frontu |

---

## Automatické aktualizace (od autora)

Jakmile vyjde nová verze, všichni uživatelé dostanou možnost aktualizace jedním kliknutím:

1. **Home Assistant integrace (`evdash_ha`) přes HACS:**
   - Každé nové vydání publikované v [GitHub Releases](https://github.com/vorcak/evdash-ha-integration/releases) se všem automaticky objeví přímo v **HACS** k aktualizaci.
2. **Firmware M5Stack CoreS3 přes `update.evdash_m5_firmware`:**
   - Integrace od verze `v1.1.0` vytváří nativní entitu **`update.evdash_m5_firmware`**, která každých 6 hodin kontroluje veřejný OTA manifest:
     ```text
     https://raw.githubusercontent.com/vorcak/evdash-ha-integration/main/firmware/version.json
     ```
   - Po kliknutí na **Instalovat** v Home Assistantu stáhne novou binárku, **ověří její velikost a SHA-256 kontrolní součet** a bezpečně ji připraví do `/config/www/ota/` — tvoje M5Stack CoreS3 si ji následně stáhne lokálně z tvého HA.
   - *(URL OTA manifestu lze kdykoli změnit v nastavení integrace: Nastavení → Zařízení a služby → evDash Kia/Hyundai → Konfigurovat.)*
   - *(Poznámka: do veřejného kanálu `firmware/` se publikují pouze čisté buildy bez osobních údajů — viz [`firmware/README.md`](firmware/README.md).)*
3. **Android aplikace `evDash Kia/Hyundai`:**
   - Aktualizace chodí automaticky přes **Google Play** (Interní testování).

---

## OTA mirror pro M5Stack CoreS3 (ruční varianta)

Chceš-li využívat OTA aktualizace firmwaru z lokálního Home Assistantu, vytvoř složku `/config/www/ota/` a nahraj do ní:
- `ha_firmware.bin` — zkompilovaný firmware z PlatformIO
- `version.json` — manifest:

```json
{
  "version": "2026.12.25-1",
  "build": 108,
  "size": 1274128,
  "sha256": "<sha256-hash-of-ha_firmware.bin>",
  "url": "http://<HA_IP>:8123/local/ota/ha_firmware.bin",
  "notes": "Popis změn"
}
```

Soubory jsou pak dostupné na `http://<HA_IP>:8123/local/ota/version.json`.

---

## Další návody a ukázky

- [Podrobný český návod (instalace + publikace na GitHub)](docs/INSTALL_CS.md)
- [Ukázkový Lovelace dashboard (YAML)](docs/LOVELACE_DASHBOARD.yaml)

---

## English Summary

> **[Full English documentation, required hardware & translated screenshots → README.en.md](README.en.md)**

**evDash Kia/Hyundai** is a HACS-compatible Home Assistant custom integration for local push EV telemetry from **M5Stack CoreS3 (OBD2 + GPS)** and the **evDash Kia/Hyundai Android / Android Auto** app.

- **Hardware:** **M5Stack CoreS3** (ESP32-S3) + **M5Stack GPS Unit v2.1 (ATGM336H-6N)** (Grove Port C, auto-detected pins/baud) + **BLE OBD2 adapter** (**vLinker MC+/FD+ BLE** or **Vgate iCar Pro BLE 4.0** — classic BT 2.0/3.0 ELM327 is *not* supported by ESP32-S3) + FAT32 microSD card for offline queue/backup + USB-C power (5 V / 1–2 A).
- **Install via HACS:** HACS → ⋮ → *Custom repositories* → add this repository URL as category **Integration**, download **evDash Kia/Hyundai**, restart Home Assistant.
- **Configure:** *Settings → Devices & Services → Add Integration → evDash Kia/Hyundai*. Enter a vehicle name, slug `car_id` (e.g. `ev9`), optional VIN (for routing multiple cars), and max cell count.
- **Webhooks:** POST JSON telemetry to `/api/webhook/evdash_telemetry` or batches (`{"batch": [...]}`) to `/api/webhook/evdash_batch`. No cloud services or API keys required.
- **Included:** 45+ sensors per vehicle (SoC, SoH, HV pack, all cell voltages & delta mV, module temps, 12V battery, TPMS, DTC), GPS tracker, daily route sensor, last 30 trips with 20m samples, and global `sensor.evdash_sync_verify`.
