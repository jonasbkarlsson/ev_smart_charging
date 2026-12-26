"""Test ev_smart_charging coordinator with chargers sharing power."""

# From HA 2026.11, pytest_homeassistant_custom_component is deprecated and replaced with pytest_homeassistant.
try:
    from pytest_homeassistant.common import MockConfigEntry  # type: ignore
except ImportError:
    from pytest_homeassistant_custom_component.common import MockConfigEntry  # type: ignore

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.const import STATE_OFF, MAJOR_VERSION, MINOR_VERSION
from homeassistant.helpers.entity_registry import async_get as async_entity_registry_get
from homeassistant.helpers.entity_registry import EntityRegistry

from custom_components.ev_smart_charging import async_setup_entry
from custom_components.ev_smart_charging.coordinator import (
    SHARED_POWER_MAX_UPDATE_DEPTH,
    EVSmartChargingCoordinator,
)
from custom_components.ev_smart_charging.const import DOMAIN

from tests.helpers.helpers import (
    MockChargerEntity,
    MockPriceEntity,
    MockSOCEntity,
    MockTargetSOCEntity,
)
from tests.price import PRICE_20220930, PRICE_20221001
from tests.const import MOCK_CONFIG_LOW_PRICE_CHARGING


async def setup_coordinator(
    hass: HomeAssistant, entry_id: str
) -> EVSmartChargingCoordinator:
    """Set up one config entry and return its coordinator"""
    config_entry = MockConfigEntry(
        domain=DOMAIN, data=MOCK_CONFIG_LOW_PRICE_CHARGING, entry_id=entry_id
    )
    if MAJOR_VERSION > 2024 or (MAJOR_VERSION == 2024 and MINOR_VERSION >= 7):
        config_entry.mock_state(hass=hass, state=ConfigEntryState.LOADED)
    config_entry.add_to_hass(hass)
    assert await async_setup_entry(hass, config_entry)
    await hass.async_block_till_done()
    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    assert isinstance(coordinator, EVSmartChargingCoordinator)

    await coordinator.switch_active_update(True)
    await coordinator.switch_apply_limit_update(False)
    await coordinator.switch_continuous_update(False)
    await coordinator.switch_ev_connected_update(True)
    await coordinator.switch_keep_on_update(False)
    await coordinator.switch_low_price_charging_update(False)
    await coordinator.switch_low_soc_charging_update(False)
    await hass.async_block_till_done()
    return coordinator


def get_charging_speeds(coordinator: EVSmartChargingCoordinator) -> set:
    """Get the charging speeds used in the charging speed schedule.
    The number of quarters must match the charging schedule."""
    schedule = coordinator.sensor.charging_schedule
    speed_schedule = coordinator.sensor.charging_speed_schedule
    assert len(speed_schedule) == len(schedule)
    for item, speed_item in zip(schedule, speed_schedule):
        assert item["start"] == speed_item["start"]
        assert item["end"] == speed_item["end"]
        assert (item["value"] != 0) == (speed_item["value"] != 0)
    return {item["value"] for item in speed_schedule if item["value"] != 0}


# pylint: disable=unused-argument
async def test_coordinator_shared_power(
    hass: HomeAssistant, skip_service_calls, set_cet_timezone, freezer
):
    """Test two chargers sharing power."""

    freezer.move_to("2022-09-30T14:00:00+02:00")

    entity_registry: EntityRegistry = async_entity_registry_get(hass)
    MockSOCEntity.create(hass, entity_registry, "50")
    MockTargetSOCEntity.create(hass, entity_registry, "62")
    MockPriceEntity.create(hass, entity_registry, 123)
    MockChargerEntity.create(hass, entity_registry, STATE_OFF)
    MockPriceEntity.set_state(hass, PRICE_20220930, PRICE_20221001)

    # 6 %/h and 12 % to charge gives 8 quarters, when charging alone.
    coordinator1 = await setup_coordinator(hass, "test1")
    coordinator2 = await setup_coordinator(hass, "test2")
    assert coordinator1.switch_shared_power is False
    assert coordinator2.switch_shared_power is False
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 8
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 8
    assert coordinator1.get_shared_quarters() == {}
    assert coordinator1.get_planned_quarters() == set()
    assert get_charging_speeds(coordinator1) == {6.0}
    assert get_charging_speeds(coordinator2) == {6.0}

    # Only one charger with shared power. No change.
    await coordinator1.switch_shared_power_update(True)
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 8
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 8
    assert len(coordinator1.get_planned_quarters()) == 8
    assert coordinator1.get_shared_quarters() == {}

    # Both chargers with shared power. Both need twice the time.
    await coordinator2.switch_shared_power_update(True)
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 16
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 16
    assert coordinator1.get_planned_quarters() == coordinator2.get_planned_quarters()
    assert (
        set(coordinator1.get_shared_quarters()) == coordinator1.get_planned_quarters()
    )
    assert len(coordinator1.get_shared_quarters()) == 16
    assert set(coordinator1.get_shared_quarters().values()) == {1}
    assert get_charging_speeds(coordinator1) == {3.0}
    assert get_charging_speeds(coordinator2) == {3.0}
    assert (
        coordinator1.sensor.extra_state_attributes["charging_speed_schedule"]
        == coordinator1.sensor.charging_speed_schedule
    )
    # Too large to be stored by the recorder.
    assert "charging_speed_schedule" in coordinator1.sensor._unrecorded_attributes

    # A new update does not change anything.
    await coordinator1.update_sensors()
    await coordinator2.update_sensors()
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 16
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 16

    # The second EV is disconnected. The first charger gets full speed.
    await coordinator2.switch_ev_connected_update(False)
    await hass.async_block_till_done()
    assert coordinator2.get_planned_quarters() == set()
    assert coordinator2.shared_power_quarters == set()
    assert coordinator1.get_shared_quarters() == {}
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 8
    assert get_charging_speeds(coordinator1) == {6.0}

    # The second EV is connected again.
    await coordinator2.switch_ev_connected_update(True)
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 16
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 16

    # Smart charging is deactivated for the second charger.
    await coordinator2.switch_active_update(False)
    await hass.async_block_till_done()
    assert coordinator2.shared_power_quarters == set()
    assert coordinator1.get_shared_quarters() == {}
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 8
    await coordinator2.switch_active_update(True)
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 16
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 16

    # Shared power is turned off for the first charger. Both get full speed.
    await coordinator1.switch_shared_power_update(False)
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 8
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 8

    coordinator1.unsubscribe_listeners()
    coordinator2.unsubscribe_listeners()


# pylint: disable=unused-argument
async def test_coordinator_shared_power_three_chargers(
    hass: HomeAssistant, skip_service_calls, set_cet_timezone, freezer
):
    """Test three chargers sharing power."""

    freezer.move_to("2022-09-30T14:00:00+02:00")

    entity_registry: EntityRegistry = async_entity_registry_get(hass)
    MockSOCEntity.create(hass, entity_registry, "50")
    MockTargetSOCEntity.create(hass, entity_registry, "62")
    MockPriceEntity.create(hass, entity_registry, 123)
    MockChargerEntity.create(hass, entity_registry, STATE_OFF)
    MockPriceEntity.set_state(hass, PRICE_20220930, PRICE_20221001)

    coordinator1 = await setup_coordinator(hass, "test1")
    coordinator2 = await setup_coordinator(hass, "test2")
    coordinator3 = await setup_coordinator(hass, "test3")

    # All three chargers with shared power. Each gets a third of the speed,
    # so three times the time is needed.
    await coordinator1.switch_shared_power_update(True)
    await coordinator2.switch_shared_power_update(True)
    await coordinator3.switch_shared_power_update(True)
    await hass.async_block_till_done()

    planned_quarters = coordinator1.get_planned_quarters()
    assert len(planned_quarters) == 24
    assert planned_quarters == coordinator2.get_planned_quarters()
    assert planned_quarters == coordinator3.get_planned_quarters()
    for coordinator in [coordinator1, coordinator2, coordinator3]:
        assert coordinator.scheduler.get_charging_number_of_quarters() == 24
        assert set(coordinator.get_shared_quarters()) == planned_quarters
        assert set(coordinator.get_shared_quarters().values()) == {2}
        assert get_charging_speeds(coordinator) == {2.0}

    # One charger stops sharing power. The other two get half the speed.
    await coordinator3.switch_shared_power_update(False)
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 16
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 16
    assert get_charging_speeds(coordinator1) == {3.0}
    assert get_charging_speeds(coordinator2) == {3.0}
    assert coordinator3.scheduler.get_charging_number_of_quarters() == 8
    assert get_charging_speeds(coordinator3) == {6.0}

    coordinator1.unsubscribe_listeners()
    coordinator2.unsubscribe_listeners()
    coordinator3.unsubscribe_listeners()


# pylint: disable=unused-argument
async def test_coordinator_shared_power_price_limit(
    hass: HomeAssistant, skip_service_calls, set_cet_timezone, freezer
):
    """Test that a price limit reduces the planned quarters when sharing power."""

    freezer.move_to("2022-09-30T14:00:00+02:00")

    entity_registry: EntityRegistry = async_entity_registry_get(hass)
    MockSOCEntity.create(hass, entity_registry, "50")
    MockTargetSOCEntity.create(hass, entity_registry, "62")
    MockPriceEntity.create(hass, entity_registry, 123)
    MockChargerEntity.create(hass, entity_registry, STATE_OFF)
    MockPriceEntity.set_state(hass, PRICE_20220930, PRICE_20221001)

    coordinator1 = await setup_coordinator(hass, "test1")
    coordinator2 = await setup_coordinator(hass, "test2")

    await coordinator1.switch_shared_power_update(True)
    await coordinator2.switch_shared_power_update(True)
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 16
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 16
    assert len(coordinator1.get_planned_quarters()) == 16

    # The 16 planned quarters have prices 17.63, 18.03, 19.05 and 24.20.
    # A price limit of 20 removes the 4 quarters with price 24.20.
    coordinator1.max_price = 20.0
    await coordinator1.switch_apply_limit_update(True)
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 12
    assert len(coordinator1.get_planned_quarters()) == 12
    # The second charger does not use a price limit. It still plans the 12
    # shared quarters, plus 2 quarters at full speed to reach the target SOC.
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 14
    assert len(coordinator2.get_planned_quarters()) == 14
    assert get_charging_speeds(coordinator1) == {3.0}
    assert get_charging_speeds(coordinator2) == {3.0, 6.0}
    assert coordinator1.get_planned_quarters().issubset(
        coordinator2.get_planned_quarters()
    )

    # Without the price limit, both chargers are back to 16 quarters.
    await coordinator1.switch_apply_limit_update(False)
    await hass.async_block_till_done()
    assert coordinator1.scheduler.get_charging_number_of_quarters() == 16
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 16
    assert get_charging_speeds(coordinator1) == {3.0}
    assert get_charging_speeds(coordinator2) == {3.0}

    coordinator1.unsubscribe_listeners()
    coordinator2.unsubscribe_listeners()


# pylint: disable=unused-argument
async def test_coordinator_shared_power_no_schedule(
    hass: HomeAssistant, skip_service_calls, set_cet_timezone, freezer
):
    """Test charging speed schedule when no charging schedule exists yet."""

    config_entry = MockConfigEntry(
        domain=DOMAIN, data=MOCK_CONFIG_LOW_PRICE_CHARGING, entry_id="test"
    )
    config_entry.add_to_hass(hass)
    coordinator = EVSmartChargingCoordinator(hass, config_entry)

    assert coordinator.get_charging_speed_schedule() is None

    coordinator.unsubscribe_listeners()


# pylint: disable=unused-argument
async def test_coordinator_shared_power_depth(
    hass: HomeAssistant, skip_service_calls, set_cet_timezone, freezer
):
    """Test that the updates between chargers sharing power are limited."""

    freezer.move_to("2022-09-30T14:00:00+02:00")

    entity_registry: EntityRegistry = async_entity_registry_get(hass)
    MockSOCEntity.create(hass, entity_registry, "50")
    MockTargetSOCEntity.create(hass, entity_registry, "62")
    MockPriceEntity.create(hass, entity_registry, 123)
    MockChargerEntity.create(hass, entity_registry, STATE_OFF)
    MockPriceEntity.set_state(hass, PRICE_20220930, PRICE_20221001)

    coordinator1 = await setup_coordinator(hass, "test1")
    coordinator2 = await setup_coordinator(hass, "test2")
    coordinator1.switch_shared_power = True
    coordinator2.switch_shared_power = True

    # At the maximum depth, the plan is stored but other chargers are not updated.
    await coordinator1.update_sensors(shared_power_depth=SHARED_POWER_MAX_UPDATE_DEPTH)
    await hass.async_block_till_done()
    assert len(coordinator1.shared_power_quarters) == 8
    assert coordinator2.shared_power_quarters == set()
    assert coordinator2.scheduler.get_charging_number_of_quarters() == 8

    coordinator1.unsubscribe_listeners()
    coordinator2.unsubscribe_listeners()
