"""Test ev_smart_charging/helpers/config_flow.py"""

from copy import deepcopy
from zoneinfo import ZoneInfo
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import async_get as async_device_registry_get
from homeassistant.helpers.device_registry import DeviceRegistry
from homeassistant.helpers.entity_registry import async_get as async_entity_registry_get
from homeassistant.helpers.entity_registry import EntityRegistry
from homeassistant.util import dt

# From HA 2026.11, pytest_homeassistant_custom_component is deprecated and replaced with pytest_homeassistant.
try:
    from pytest_homeassistant.common import MockConfigEntry  # type: ignore
except ImportError:
    from pytest_homeassistant_custom_component.common import MockConfigEntry  # type: ignore

from custom_components.ev_smart_charging.helpers.config_flow import (
    DeviceNameCreator,
    FindEntity,
    FlowValidator,
)
from custom_components.ev_smart_charging.const import (
    BUTTON,
    DOMAIN,
    NAME,
    Platform,
    PLATFORM_NORDPOOL,
    PLATFORM_OCPP,
    PLATFORM_BAVARIANDATA,
    PLATFORM_TESLA_FLEET,
    PLATFORM_VW,
    SENSOR,
    SWITCH,
)

from tests.const import (
    MOCK_CONFIG_ALL,
    MOCK_CONFIG_USER_NO_CHARGER,
    MOCK_CONFIG_USER,
    MOCK_CONFIG_USER_WITH_CHARGING_STATE,
    MOCK_CONFIG_USER_WRONG_CHARGER,
    MOCK_CONFIG_USER_WRONG_PRICE,
)
from tests.helpers.helpers import (
    MockBavarianDataSOCEntity,
    MockBavarianDataTargetSOCEntity,
    MockChargerEntity,
    MockPriceEntity,
    MockPriceEntityEnergiDataService,
    MockPriceEntityEntsoe,
    MockPriceEntityGeneric,
    MockPriceEntityTGE,
    MockSOCEntity,
    MockTargetSOCEntity,
    MockTeslaFleetSOCEntity,
    MockTeslaFleetTargetSOCEntity,
)
from tests.price import PRICE_THIRTEEN_LIST


async def test_validate_step_user_price(hass: HomeAssistant, freezer):
    """Test the price entity in test_validate_step_user."""

    dt.set_default_time_zone(ZoneInfo(key="Europe/Stockholm"))
    freezer.move_to("2022-10-01T14:00:00+02:00")

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    # Check with no price entity
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) == (
        "base",
        "price_not_found",
    )

    # Check with wrong domain
    entity_registry.async_get_or_create(
        domain=BUTTON,
        platform=PLATFORM_NORDPOOL,
        unique_id="kwh_se3_sek_2_10_0",
    )
    assert entity_registry.async_is_registered("button.nordpool_kwh_se3_sek_2_10_0")
    hass.states.async_set("button.nordpool_kwh_se3_sek_2_10_0", "123")
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER_WRONG_PRICE) == (
        "base",
        "sensor_is_not_price",
    )

    # Check with price entity without attributes
    entity_registry.async_get_or_create(
        domain=SENSOR,
        platform=PLATFORM_NORDPOOL,
        unique_id="kwh_se3_sek_2_10_0",
    )
    assert entity_registry.async_is_registered("sensor.nordpool_kwh_se3_sek_2_10_0")
    hass.states.async_set("sensor.nordpool_kwh_se3_sek_2_10_0", "123")
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) == (
        "base",
        "sensor_is_not_price",
    )

    # Check with price entity with current_price
    hass.states.async_set(
        "sensor.nordpool_kwh_se3_sek_2_10_0", "123", {"current_price": 123}
    )
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) == (
        "base",
        "sensor_is_not_price",
    )

    # Check with price entity with current_price and raw_today
    hass.states.async_set(
        "sensor.nordpool_kwh_se3_sek_2_10_0",
        "123",
        {"current_price": 123, "raw_today": None},
    )
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) == (
        "base",
        "sensor_is_not_price",
    )

    # Check with price entity with current_price, raw_today and raw_tomorrow
    hass.states.async_set(
        "sensor.nordpool_kwh_se3_sek_2_10_0",
        "123",
        {"current_price": 123, "raw_today": PRICE_THIRTEEN_LIST, "raw_tomorrow": None},
    )
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) == (
        "base",
        "ev_soc_not_found",
    )


async def test_validate_step_user_soc(hass: HomeAssistant, freezer):
    """Test the soc entities in test_validate_step_user."""

    dt.set_default_time_zone(ZoneInfo(key="Europe/Stockholm"))
    freezer.move_to("2022-10-01T14:00:00+02:00")

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    # First create a price entity
    MockPriceEntity.create(hass, entity_registry)

    # Check with no soc entity
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) == (
        "base",
        "ev_soc_not_found",
    )

    # Check with non-float soc entity
    entity_registry.async_get_or_create(
        domain=SENSOR,
        platform=PLATFORM_VW,
        unique_id="state_of_charge",
    )
    assert entity_registry.async_is_registered(
        "sensor.volkswagen_we_connect_id_state_of_charge"
    )
    hass.states.async_set(
        "sensor.volkswagen_we_connect_id_state_of_charge",
        "abc",
    )
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) == (
        "base",
        "ev_soc_invalid_data",
    )

    # Check with out-of-range float soc entity
    hass.states.async_set(
        "sensor.volkswagen_we_connect_id_state_of_charge",
        "100.1",
    )
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) == (
        "base",
        "ev_soc_invalid_data",
    )

    # Check with out-of-range float soc entity
    hass.states.async_set(
        "sensor.volkswagen_we_connect_id_state_of_charge",
        "-0.1",
    )
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) == (
        "base",
        "ev_soc_invalid_data",
    )

    # Check with correct soc entity
    hass.states.async_set(
        "sensor.volkswagen_we_connect_id_state_of_charge",
        "55",
    )
    assert FlowValidator.validate_step_user(hass, deepcopy(MOCK_CONFIG_USER)) == (
        "base",
        "ev_target_soc_not_found",
    )


async def test_validate_step_user_target_soc(hass: HomeAssistant, freezer):
    """Test the target soc entities in test_validate_step_user."""

    dt.set_default_time_zone(ZoneInfo(key="Europe/Stockholm"))
    freezer.move_to("2022-10-01T14:00:00+02:00")

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    # First create a price and soc entities
    MockPriceEntity.create(hass, entity_registry)
    MockSOCEntity.create(hass, entity_registry)

    # Check with no target soc entity
    assert FlowValidator.validate_step_user(hass, deepcopy(MOCK_CONFIG_USER)) == (
        "base",
        "ev_target_soc_not_found",
    )

    # Check with non-float target soc entity
    entity_registry.async_get_or_create(
        domain=SENSOR,
        platform=PLATFORM_VW,
        unique_id="target_state_of_charge",
    )
    assert entity_registry.async_is_registered(
        "sensor.volkswagen_we_connect_id_target_state_of_charge"
    )
    hass.states.async_set(
        "sensor.volkswagen_we_connect_id_target_state_of_charge",
        "abc",
    )
    assert FlowValidator.validate_step_user(hass, deepcopy(MOCK_CONFIG_USER)) == (
        "base",
        "ev_target_soc_invalid_data",
    )

    # Check with out-of-range float target soc entity
    hass.states.async_set(
        "sensor.volkswagen_we_connect_id_target_state_of_charge",
        "100.1",
    )
    assert FlowValidator.validate_step_user(hass, deepcopy(MOCK_CONFIG_USER)) == (
        "base",
        "ev_target_soc_invalid_data",
    )

    # Check with out-of-range float target soc entity
    hass.states.async_set(
        "sensor.volkswagen_we_connect_id_target_state_of_charge",
        "-0.1",
    )
    assert FlowValidator.validate_step_user(hass, deepcopy(MOCK_CONFIG_USER)) == (
        "base",
        "ev_target_soc_invalid_data",
    )

    # Check with correct target soc entity
    hass.states.async_set(
        "sensor.volkswagen_we_connect_id_target_state_of_charge",
        "55",
    )
    assert FlowValidator.validate_step_user(hass, deepcopy(MOCK_CONFIG_USER)) == (
        "base",
        "charger_control_switch_not_found",
    )


async def test_validate_step_user_charger(hass: HomeAssistant, freezer):
    """Test the charger entity in test_validate_step_user."""

    dt.set_default_time_zone(ZoneInfo(key="Europe/Stockholm"))
    freezer.move_to("2022-10-01T14:00:00+02:00")

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    # First create a price, soc and target soc entities
    MockPriceEntity.create(hass, entity_registry)
    MockSOCEntity.create(hass, entity_registry)
    MockTargetSOCEntity.create(hass, entity_registry)

    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER_NO_CHARGER) is None
    assert FlowValidator.validate_step_user(hass, deepcopy(MOCK_CONFIG_USER)) == (
        "base",
        "charger_control_switch_not_found",
    )

    # Check with wrong domain
    entity_registry.async_get_or_create(
        domain=BUTTON,
        platform=PLATFORM_OCPP,
        unique_id="charge_control",
    )
    assert entity_registry.async_is_registered("button.ocpp_charge_control")
    hass.states.async_set(
        "button.ocpp_charge_control",
        "55",
    )
    assert FlowValidator.validate_step_user(
        hass, deepcopy(MOCK_CONFIG_USER_WRONG_CHARGER)
    ) == (
        "base",
        "charger_control_switch_not_switch",
    )

    # Check with correct domain
    entity_registry.async_get_or_create(
        domain=SWITCH,
        platform=PLATFORM_OCPP,
        unique_id="charge_control",
    )
    assert entity_registry.async_is_registered("switch.ocpp_charge_control")
    hass.states.async_set(
        "switch.ocpp_charge_control",
        "55",
    )
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER) is None


async def test_validate_step_user_charging_state(hass: HomeAssistant, freezer):
    """Test the charging state entity in test_validate_step_user."""

    dt.set_default_time_zone(ZoneInfo(key="Europe/Stockholm"))
    freezer.move_to("2022-10-01T14:00:00+02:00")

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    # First create a price, soc and target soc entities
    MockPriceEntity.create(hass, entity_registry)
    MockSOCEntity.create(hass, entity_registry)
    MockTargetSOCEntity.create(hass, entity_registry)

    # Check with no charging state entity
    assert FlowValidator.validate_step_user(hass, MOCK_CONFIG_USER_NO_CHARGER) is None

    # Check with non-existent charging state entity
    assert FlowValidator.validate_step_user(
        hass, deepcopy(MOCK_CONFIG_USER_WITH_CHARGING_STATE)
    ) == (
        "base",
        "charging_state_entity_not_found",
    )

    # Check with correct charging state entity
    entity_registry.async_get_or_create(
        domain=Platform.BINARY_SENSOR,
        platform=PLATFORM_OCPP,
        unique_id="charging_state",
    )
    assert entity_registry.async_is_registered("binary_sensor.ocpp_charging_state")
    hass.states.async_set(
        "binary_sensor.ocpp_charging_state",
        "on",
    )
    assert (
        FlowValidator.validate_step_user(
            hass, deepcopy(MOCK_CONFIG_USER_WITH_CHARGING_STATE)
        )
        is None
    )


async def test_find_entity(hass: HomeAssistant):
    """Test the FindEntity."""

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    # First create a couple of entities
    assert FindEntity.find_price_sensor(hass) == ""

    assert FindEntity.find_entsoe_sensor(hass) == ""
    MockPriceEntityEntsoe.create(hass, entity_registry)
    assert FindEntity.find_price_sensor(hass).startswith("sensor.entsoe")

    assert FindEntity.find_tge_sensor(hass) == ""
    MockPriceEntityTGE.create(hass, entity_registry)
    assert FindEntity.find_price_sensor(hass).startswith("sensor.tge")

    assert FindEntity.find_energidataservice_sensor(hass) == ""
    MockPriceEntityEnergiDataService.create(hass, entity_registry)
    assert FindEntity.find_price_sensor(hass).startswith("sensor.energidataservice")

    assert FindEntity.find_nordpool_sensor(hass) == ""
    MockPriceEntity.create(hass, entity_registry)
    assert FindEntity.find_price_sensor(hass).startswith("sensor.nordpool")

    assert FindEntity.find_generic_sensor(hass) == ""
    MockPriceEntityGeneric.create(hass, entity_registry)
    assert FindEntity.find_generic_sensor(hass).startswith("sensor.generic")

    assert FindEntity.find_vw_soc_sensor(hass) == ""
    MockSOCEntity.create(hass, entity_registry)
    assert FindEntity.find_vw_target_soc_sensor(hass) == ""
    MockTargetSOCEntity.create(hass, entity_registry)
    assert FindEntity.find_ocpp_device(hass) == ""
    MockChargerEntity.create(hass, entity_registry)

    # Now test and confirm that all can be found
    assert FindEntity.find_nordpool_sensor(hass) != ""
    assert FindEntity.find_energidataservice_sensor(hass) != ""
    assert FindEntity.find_entsoe_sensor(hass) != ""
    assert FindEntity.find_vw_soc_sensor(hass) != ""
    assert FindEntity.find_vw_target_soc_sensor(hass) != ""
    assert FindEntity.find_ocpp_device(hass) != ""


async def test_device_name_creator(hass: HomeAssistant):
    """Test the FindEntity."""

    device_registry: DeviceRegistry = async_device_registry_get(hass)
    names = []

    config_entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG_ALL, entry_id="test")
    config_entry.add_to_hass(hass)
    assert (name := DeviceNameCreator.create(hass)) == NAME
    names.append(name)
    device_registry.async_get_or_create(
        config_entry_id=config_entry.entry_id,
        name=name,
        identifiers={(DOMAIN, config_entry.entry_id)},
    )

    config_entry2 = MockConfigEntry(
        domain=DOMAIN, data=MOCK_CONFIG_ALL, entry_id="test2"
    )
    config_entry2.add_to_hass(hass)
    assert (name2 := DeviceNameCreator.create(hass)) not in names
    names.append(name2)
    device_registry.async_get_or_create(
        config_entry_id=config_entry2.entry_id,
        name=name2,
        identifiers={(DOMAIN, config_entry2.entry_id)},
    )

    assert (name3 := DeviceNameCreator.create(hass)) not in names

    # Use incorrect device name to provoke ValueError
    name3 = f"{NAME} abc"
    config_entry3 = MockConfigEntry(
        domain=DOMAIN, data=MOCK_CONFIG_ALL, entry_id="test3"
    )
    config_entry3.add_to_hass(hass)
    device_registry.async_get_or_create(
        config_entry_id=config_entry3.entry_id,
        name=name3,
        identifiers={(DOMAIN, config_entry3.entry_id)},
    )
    assert (name4 := DeviceNameCreator.create(hass)) not in names
    assert NAME in name4


async def test_find_tesla_fleet_entity(hass: HomeAssistant):
    """Test the FindEntity for Tesla Fleet."""

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    # Initially no Tesla Fleet entities should be found
    assert FindEntity.find_tesla_fleet_soc_sensor(hass) == ""
    assert FindEntity.find_tesla_fleet_target_soc_sensor(hass) == ""

    # Create Tesla Fleet SOC entity
    MockTeslaFleetSOCEntity.create(hass, entity_registry)
    assert FindEntity.find_tesla_fleet_soc_sensor(hass) != ""
    assert "battery_level" in FindEntity.find_tesla_fleet_soc_sensor(hass)

    # Create Tesla Fleet Target SOC entity
    MockTeslaFleetTargetSOCEntity.create(hass, entity_registry)
    assert FindEntity.find_tesla_fleet_target_soc_sensor(hass) != ""
    assert "charge_limit" in FindEntity.find_tesla_fleet_target_soc_sensor(hass)


async def test_find_ev_soc_sensor_priority(hass: HomeAssistant):
    """Test that find_ev_soc_sensor prefers Tesla Fleet over VW."""

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    # No EV entities -> empty string
    assert FindEntity.find_ev_soc_sensor(hass) == ""
    assert FindEntity.find_ev_target_soc_sensor(hass) == ""

    # Only VW entities -> returns VW
    MockSOCEntity.create(hass, entity_registry)
    MockTargetSOCEntity.create(hass, entity_registry)
    assert "volkswagen" in FindEntity.find_ev_soc_sensor(hass)
    assert "volkswagen" in FindEntity.find_ev_target_soc_sensor(hass)

    # Add Tesla Fleet entities -> now prefers Tesla Fleet
    MockTeslaFleetSOCEntity.create(hass, entity_registry)
    MockTeslaFleetTargetSOCEntity.create(hass, entity_registry)
    assert "tesla_fleet" in FindEntity.find_ev_soc_sensor(hass)
    assert "tesla_fleet" in FindEntity.find_ev_target_soc_sensor(hass)


async def test_find_tesla_fleet_soc_excludes_usable(hass: HomeAssistant):
    """Test that find_tesla_fleet_soc_sensor excludes usable_battery_level."""

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    # Create a usable_battery_level entity (should be excluded)
    entity_registry.async_get_or_create(
        domain=SENSOR,
        platform=PLATFORM_TESLA_FLEET,
        unique_id="usable_battery_level",
    )
    hass.states.async_set("sensor.tesla_fleet_usable_battery_level", "50")
    assert FindEntity.find_tesla_fleet_soc_sensor(hass) == ""

    # Create the correct battery_level entity
    MockTeslaFleetSOCEntity.create(hass, entity_registry)
    assert FindEntity.find_tesla_fleet_soc_sensor(hass) != ""
    assert "usable" not in FindEntity.find_tesla_fleet_soc_sensor(hass)


async def test_find_bavariandata_entity(hass: HomeAssistant):
    """Test the FindEntity for BavarianData."""

    entity_registry: EntityRegistry = async_entity_registry_get(hass)

    assert FindEntity.find_bavariandata_soc_sensor(hass) == ""
    assert FindEntity.find_bavariandata_target_soc_sensor(hass) == ""

    # A sibling whose unique id only starts the same way must not match.
    entity_registry.async_get_or_create(
        domain=SENSOR,
        platform=PLATFORM_BAVARIANDATA,
        unique_id="WBA00000000000000_soc_estimate_testing",
    )
    assert FindEntity.find_bavariandata_soc_sensor(hass) == ""

    MockBavarianDataSOCEntity.create(hass, entity_registry)
    assert (
        FindEntity.find_bavariandata_soc_sensor(hass)
        == MockBavarianDataSOCEntity.ENTITY_ID
    )

    MockBavarianDataTargetSOCEntity.create(hass, entity_registry)
    assert (
        FindEntity.find_bavariandata_target_soc_sensor(hass)
        == MockBavarianDataTargetSOCEntity.ENTITY_ID
    )

    # Reached through the generic finders as well.
    assert FindEntity.find_ev_soc_sensor(hass) == MockBavarianDataSOCEntity.ENTITY_ID
    assert (
        FindEntity.find_ev_target_soc_sensor(hass)
        == MockBavarianDataTargetSOCEntity.ENTITY_ID
    )
