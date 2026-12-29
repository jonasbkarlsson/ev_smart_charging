# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

EV Smart Charging is a HACS custom integration for Home Assistant (domain `ev_smart_charging`, code in `custom_components/ev_smart_charging/`). It reads electricity prices from a price sensor and turns an EV charger switch on/off during the cheapest 15-minute intervals ("quarters"). User docs live in README.md and the GitHub wiki.

## Commands

```bash
pip install -r requirements_dev.txt -r requirements_test.txt -r requirements_style.txt   # see scripts/setup (devcontainer postCreate)
pytest tests                                                   # all tests (asyncio_mode=auto, testpaths=tests in pyproject.toml)
pytest tests/test_init.py -k test_setup_unload_and_reload_entry   # single test
pytest -n auto --cov custom_components.ev_smart_charging --cov-report term-missing tests   # as CI does
black .                                                        # Black is pinned in requirements_style.txt (line length 88); CI runs `black --check --diff .` and fails on unformatted code; flake8/isort config is in setup.cfg
scripts/pytest_all_ha_versions_python314                       # matrix over many HA versions (also _python311/312/313)
```

- CI (`.github/workflows/pull.yml`) runs HACS + hassfest validation, black, and tests on Python 3.11–3.14, each with its own `requirements_testXXX.txt` (pinned HA / test-plugin versions differ per Python version). Codecov upload is from 3.14 only.
- The code intentionally supports a wide range of HA versions (README says 2023.4+), so version-compat shims (`try/except ImportError`, `MAJOR_VERSION`/`MINOR_VERSION` checks in coordinator.py) are deliberate. Don't remove them or use newer-only HA APIs without a fallback.
- `tests/conftest.py` supports both `pytest_homeassistant_custom_component` and, since HA 2026.11, core's `pytest_homeassistant`; keep both import paths working.
- Release versioning: `scripts/update_const` and `scripts/update_manifest.py` rewrite the version in `const.py` and `manifest.json`.

## Architecture

- `__init__.py` — sets up the config entry, creates one `EVSmartChargingCoordinator`, forwards to platforms (`sensor`, `switch`, `number`, `select`, `button`), registers services, handles reload and config-entry migration.
- `coordinator.py` — **not** a `DataUpdateCoordinator`; it is a custom class that subscribes to HA events (price sensor/SOC/charger/device-registry state changes, `async_track_time_change` quarter ticks, periodic charging-state check) and drives everything:
  - `update_state` / `update_sensors` recompute the schedule and decide whether the charger should be on.
  - `turn_on_charging` / `turn_off_charging` call `switch.turn_on/off` on the configured charger entity (wrapped by `ChargerSwitch`).
  - `switch_*_update` methods are called by the switch entities (active, continuous, opportunistic, low price/SOC charging, keep-on, EV connected, …) so entity state changes feed back into scheduling.
  - Entities register themselves with the coordinator (`add_sensor`, entity-id lookups by unique_id) rather than the coordinator owning them.
- `helpers/price_adaptor.py` + `helpers/raw.py` — normalize the many supported price integrations (Nord Pool, Energi Data Service, GE-Spot, Entso-e, TGE, generic template format) into a `Raw` object of 15-minute price items (60-minute data is expanded). `PriceFormat`/`convert_raw_item` handle per-platform attribute names. Timezone/DST handling here is subtle; there are dedicated DST tests.
- `helpers/coordinator.py` — pure scheduling logic: `get_lowest_quarters` (continuous vs non-continuous), start/ready-quarter-to-UTC conversion, and the `Scheduler` class that builds a base schedule from prices and derives the final schedule from parameters (max price, opportunistic levels, min SOC, etc.).
- `helpers/config_flow.py` + `config_flow.py` — config/options flow; `FindEntity` auto-detects price sensors, VW/Tesla SOC sensors, and OCPP devices.
- `helpers/general.py` — validators, `get_parameter` (options override data), quarter-index helpers.
- `const.py` — all `CONF_*` keys, defaults, charging-status strings, `VERSION`. User-facing strings are in `translations/{en,da,nb,nl,sv}.json`; add new keys to all of them (see "Translations").

## Tests

`tests/` mirrors the modules (`test_switch.py`, `test_config_flow.py`, `tests/coordinator/`, `tests/helpers/`). Price fixtures are in `tests/price*.py`, `tests/schedule.py` and `tests/const.py`. The project aims for high coverage, so new logic should come with tests.

## Translations

User-facing strings live in `custom_components/ev_smart_charging/translations/{en,da,nb,nl,sv,ar}.json` (add any new key to all of them). When writing or updating translations:

1. **English (`en.json`) is the original language version.** All other languages are translated from it. Add new strings to `en.json` first, then translate; never introduce a key only in a non-English file.
2. **Use the same terminology as Home Assistant** for HA-specific concepts (e.g. `entity`, `sensor`, `switch`, `input boolean`, `state`, `attribute`, `automation`, `service call`, `configuration`). Match the wording Home Assistant itself uses for those items in each language rather than inventing a new term.
3. **Reuse existing translations in this project.** Before translating a term or phrase, check the other entries (and other language files) for how the same concept is already rendered; keep using that translation instead of introducing a second synonym (e.g. the same word for "charging", "EV", "charger", "price sensor", "opportunistic" everywhere they appear).
4. **Be consistent.** The same English term must get the same translation across all keys in a file (and across `config`/`options` sections and repeated labels such as `sensor` attributes vs `number`/`switch` names); keep formatting and punctuation consistent with the surrounding translations (e.g. trailing periods where English has them, preserved technical tokens such as `SOC`, `type2`, `(input_boolean)`).

