# Podrobný návod k instalaci a nahrání na GitHub (evDash Kia/Hyundai)

Tento návod pokrývá jak **nahrání tohoto repozitáře na tvůj GitHub** (aby si ho mohl kdokoli nainstalovat jedním kliknutím přes HACS), tak **instalaci a otestování v Home Assistantu**.

---

## 0. Potřebný hardware (checklist)

- [ ] **M5Stack CoreS3** (ESP32-S3, Wi-Fi 2,4 GHz + BLE 5.0)
- [ ] **M5Stack GPS Unit v2.1 (ATGM336H-6N)** + Grove kabel do **Port C (UART)**
- [ ] **BLE OBD2 adaptér** — **vLinker MC+ BLE**, **vLinker FD+ BLE** nebo **Vgate iCar Pro BLE 4.0** *(pozor: staré BT Classic ELM327 nefungují s ESP32-S3)*
- [ ] **microSD karta (FAT32)** pro offline frontu, 24h ověřenou zálohu a CSV log jízd
- [ ] **USB-C napájení v autě** (5 V / 1–2 A)
- [ ] *(Volitelně)* Android telefon s aplikací **evDash Kia/Hyundai** (Android Auto + BLE→HA bridge)

---

## 1. Jak nahrát integraci na GitHub

1. Přihlas se na [github.com](https://github.com) a vytvoř nový **veřejný (Public)** repozitář, např. `evdash-ha-integration`.
   - **Nezaškrtávej** *Add a README file* ani *.gitignore* (repozitář musí být prázdný).
2. V souboru `custom_components/evdash_ha/manifest.json` a v `README.md` je nastaveno GitHub uživatelské jméno `vorcak`.
3. Ve složce `D:\AI\gemini\evdash_ha_integration` spusť v PowerShellu:

```powershell
Set-Location "D:\AI\gemini\evdash_ha_integration"
git remote add origin https://github.com/vorcak/evdash-ha-integration.git
git push -u origin main
```

4. *(Doporučeno pro HACS)* Na GitHubu otevři **Releases → Create a new release**:
   - Tag: `v1.0.0`
   - Název: `v1.0.0 — Initial release`
   - Klikni na **Publish release**.

Hotovo! Teď můžeš komukoli poslat odkaz na svůj GitHub repozitář.

---

## 2. Jak si integraci nainstaluje kdokoli jiný do Home Assistantu

### Přes HACS (nejjednodušší)
1. V Home Assistantu otevři **HACS**.
2. Vpravo nahoře klikni na **⋮ → Vlastní repozitáře**.
3. Do pole URL zadej `https://github.com/vorcak/evdash-ha-integration`, vyber kategorii **Integrace** a potvrď **Přidat**.
4. Klikni na přidaný záznam **evDash Kia/Hyundai** → **Stáhnout**.
5. **Restartuj Home Assistant** (*Vývojářské nástroje → Restartovat*).

### Ručně (bez HACS)
1. Stáhni si ZIP z GitHubu a rozbal ho.
2. Zkopíruj složku `custom_components/evdash_ha` do `/config/custom_components/evdash_ha` (přes Samba, SSH nebo Studio Code Server).
3. Restartuj Home Assistant.

---

## 3. Přidání vozidla v Home Assistantu

1. Otevři **Nastavení → Zařízení a služby → Přidat integraci**.
2. Vyhledej **evDash Kia/Hyundai**.
3. Vyplň:
   - **Název vozidla:** např. `Kia EV9`
   - **ID vozidla:** např. `ev9` (bez mezer a diakritiky)
   - **VIN:** volitelné (doporučeno, pokud posíláš data z více aut do stejného HA)
   - **Max. počet článků:** `152` pro EV9, `192` pro EV6 (nebo jiný dle auta)
4. Klikni na **Odeslat**. Vytvoří se zařízení **evDash Kia EV9** se všemi entitami.

---

## 4. Otestování, že webhook funguje

V PowerShellu nebo terminálu pošli testovací požadavek (nahraď `<HA_IP>` IP adresou svého Home Assistantu):

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://<HA_IP>:8123/api/webhook/evdash_telemetry" `
  -ContentType "application/json" `
  -Body '{"socPerc":80.5,"sohPerc":99.0,"batPowerKw":12.4,"speedKmh":52,"tripKm":3.2,"gpsLat":50.087,"gpsLon":14.421}'
```

Ve **Vývojářské nástroje → Stavy** vyhledej `sensor.evdash_ev9_soc` — musí zobrazovat `80.5 %`.

---

## 5. Využití s Android aplikací `evDash Kia/Hyundai` a M5Stack CoreS3

- **M5Stack CoreS3:** posílá data na `http://<HA_IP>:8123/api/webhook/evdash_telemetry` a offline dávky na `http://<HA_IP>:8123/api/webhook/evdash_batch`. Před promazáním záloh na SD kartě ověřuje stav `sensor.evdash_sync_verify`.
- **Android aplikace `evDash Kia/Hyundai`:** připojuje se přímo přes OAuth2 k tvému Home Assistantu (lokálně nebo přes WireGuard VPN) a čte přesně tyto názvy entit (`sensor.evdash_<id>_*`, `sensor.trasa_evdash_<id>`, `sensor.<id>_vybrana_jazda`, `device_tracker.evdash_<id>_car`).
  - **Odkaz na Google Play (Interní testování):** https://play.google.com/apps/internaltest/4700700751167789477 *(instalace z Google Play automaticky aktivuje Android Auto; pro přidání mezi testery otevři [Issue na GitHubu](https://github.com/vorcak/evdash-ha-integration/issues)).*
- **Výběr vozidla bez složitých úprav:** Pokud používáš víc vozidel (`ev9b`, `ev9c`, `ev6`), přidej integraci **evDash Kia/Hyundai** 3× s odpovídajícími `car_id` a `vin`.

---

## 6. Ukázkový dashboard

Připravený YAML najdeš v [`docs/LOVELACE_DASHBOARD.yaml`](LOVELACE_DASHBOARD.yaml) — stačí nahradit `ev9` svým `car_id` a vložit do karty v Home Assistantu (*Upravit dashboard → Přidat kartu → Ruční*).
