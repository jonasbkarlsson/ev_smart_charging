"""Helper functions"""

from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_registry import EntityRegistry
from homeassistant.util import dt as dt_util

from custom_components.ev_smart_charging.const import (
    PLATFORM_ENERGIDATASERVICE,
    PLATFORM_ENTSOE,
    PLATFORM_GENERIC,
    PLATFORM_GESPOT,
    PLATFORM_NORDPOOL,
    PLATFORM_OCPP,
    PLATFORM_STROMLIGNING,
    PLATFORM_TESLA_FLEET,
    PLATFORM_TGE,
    PLATFORM_VW,
    SENSOR,
    SWITCH,
)
from custom_components.ev_smart_charging.helpers.raw import Raw, PriceFormat
from tests.price import PRICE_THIRTEEN_LIST


class MockPriceEntity:
    """Mockup for price entity"""

    @staticmethod
    def create(
        hass: HomeAssistant, entity_registry: EntityRegistry, price: float = 123
    ):
        """Create a correct price entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_NORDPOOL,
            unique_id="kwh_se3_sek_2_10_0",
        )
        # NOTE: We intentionally seed with PRICE_THIRTEEN_LIST (a truncated list)
        # because the config flow validation logic has branches that trigger
        # specific error messages when the 'tomorrow' / incomplete data shape
        # is present. Using a full 24h list here would bypass those branches
        # and make tests assert different (incorrect for our scenario) errors.
        MockPriceEntity.set_state(hass, PRICE_THIRTEEN_LIST, None, price)

    @staticmethod
    def set_state(
        hass: HomeAssistant,
        new_raw_today: list | None,
        new_raw_tomorrow: list | None,
        new_price: float | str | None = None,
    ) -> None:
        """Set state of MockPriceEntity"""

        # Find current price
        if new_price is None:
            new_price = "unavailable"
            if new_raw_today and (
                price := Raw(new_raw_today, PLATFORM_NORDPOOL).get_value(dt_util.now())
            ):
                new_price = price
            if new_raw_tomorrow and (
                price := Raw(new_raw_tomorrow, PLATFORM_NORDPOOL).get_value(
                    dt_util.now()
                )
            ):
                new_price = price

        # Set state
        hass.states.async_set(
            "sensor.nordpool_kwh_se3_sek_2_10_0",
            f"{new_price}",
            {
                "current_price": new_price,
                "raw_today": new_raw_today,
                "raw_tomorrow": new_raw_tomorrow,
            },
        )


class MockPriceEntityEnergiDataService:
    """Mockup for price entity Energi Data Service"""

    @staticmethod
    def create(
        hass: HomeAssistant, entity_registry: EntityRegistry, price: float = 123
    ):
        """Create a correct price entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_ENERGIDATASERVICE,
            unique_id="energi_data_service",
        )
        MockPriceEntityEnergiDataService.set_state(hass, None, None, price)

    @staticmethod
    def set_state(
        hass: HomeAssistant,
        new_raw_today: list | None,
        new_raw_tomorrow: list | None,
        new_price: float | str | None = None,
    ) -> None:
        """Set state of MockPriceEntity"""

        # Find current price
        if new_price is None:
            new_price = "unavailable"
            price_format = PriceFormat(PLATFORM_ENERGIDATASERVICE)
            if new_raw_today and (
                price := Raw(new_raw_today, price_format).get_value(dt_util.now())
            ):
                new_price = price
            if new_raw_tomorrow and (
                price := Raw(new_raw_tomorrow, price_format).get_value(dt_util.now())
            ):
                new_price = price

        # Set state
        hass.states.async_set(
            "sensor.energidataservice_energi_data_service",
            f"{new_price}",
            {
                "current_price": new_price,
                "raw_today": new_raw_today,
                "raw_tomorrow": new_raw_tomorrow,
            },
        )


class MockPriceEntityEntsoe:
    """Mockup for price entity Entsoe"""

    @staticmethod
    def create(
        hass: HomeAssistant, entity_registry: EntityRegistry, price: float = 123
    ):
        """Create a correct price entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_ENTSOE,
            unique_id="average_electricity_price",
        )
        MockPriceEntityEntsoe.set_state(hass, None, None, price)

    @staticmethod
    def set_state(
        hass: HomeAssistant,
        new_raw_today: list | None,
        new_raw_tomorrow: list | None,
        new_price: float | str | None = None,
    ) -> None:
        """Set state of MockPriceEntity"""

        # Find current price
        if new_price is None:
            new_price = "unavailable"
            price_format = PriceFormat(PLATFORM_ENTSOE)
            if new_raw_today and (
                price := Raw(new_raw_today, price_format).get_value(dt_util.now())
            ):
                new_price = price
            if new_raw_tomorrow and (
                price := Raw(new_raw_tomorrow, price_format).get_value(dt_util.now())
            ):
                new_price = price

        # Set state
        hass.states.async_set(
            "sensor.entsoe_average_electricity_price",
            f"{new_price}",
            {
                "prices_today": new_raw_today,
                "prices_tomorrow": new_raw_tomorrow,
            },
        )


class MockPriceEntityTGE:
    """Mockup for price entity TGE"""

    @staticmethod
    def create(
        hass: HomeAssistant, entity_registry: EntityRegistry, price: float = 123
    ):
        """Create a correct price entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_TGE,
            unique_id="tge_sensor_fixing1_rate",
        )
        MockPriceEntityTGE.set_state(hass, None, None, price)

    @staticmethod
    def set_state(
        hass: HomeAssistant,
        new_raw_today: list | None,
        new_raw_tomorrow: list | None,
        new_price: float | str | None = None,
    ) -> None:
        """Set state of MockPriceEntity"""

        # Find current price
        if new_price is None:
            new_price = "unavailable"
            price_format = PriceFormat(PLATFORM_TGE)
            if new_raw_today and (
                price := Raw(new_raw_today, price_format).get_value(dt_util.now())
            ):
                new_price = price
            if new_raw_tomorrow and (
                price := Raw(new_raw_tomorrow, price_format).get_value(dt_util.now())
            ):
                new_price = price

        # Set state
        hass.states.async_set(
            "sensor.tge_sensor_fixing1_rate",
            f"{new_price}",
            {
                "prices_today": new_raw_today,
                "prices_tomorrow": new_raw_tomorrow,
            },
        )


class MockPriceEntityStromligning:
    """Mockup for price entity Stromligning"""

    @staticmethod
    def create(
        hass: HomeAssistant, entity_registry: EntityRegistry, price: float = 123
    ):
        """Create a correct price entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_STROMLIGNING,
            unique_id="daily_prices_01kawz5n3rm2kx8jy1ptc5a3qz",
            suggested_object_id="stromligning_daily_prices",
        )
        MockPriceEntityStromligning.set_state(hass, None, None, price)

    @staticmethod
    def set_state(
        hass: HomeAssistant,
        new_raw_today: list | None,
        new_raw_tomorrow: list | None,
        new_price: float | str | None = None,
    ) -> None:
        """Set state of MockPriceEntityStromligning"""

        # Find current price
        if new_price is None:
            new_price = "unavailable"
            price_format = PriceFormat(PLATFORM_STROMLIGNING)
            if new_raw_today and (
                price := Raw(new_raw_today, price_format).get_value(dt_util.now())
            ):
                new_price = price
            if new_raw_tomorrow and (
                price := Raw(new_raw_tomorrow, price_format).get_value(dt_util.now())
            ):
                new_price = price

        # Set state
        hass.states.async_set(
            "sensor.stromligning_daily_prices",
            f"{new_price}",
            {
                "today": [item["value"] for item in new_raw_today or []],
                "tomorrow": [item["value"] for item in new_raw_tomorrow or []],
                "raw_today": new_raw_today or [],
                "raw_tomorrow": new_raw_tomorrow or [],
                "tomorrow_valid": bool(new_raw_tomorrow),
                "forecast_data": False,
            },
        )


class MockPriceEntityGeneric:
    """Mockup for a generic price entity"""

    @staticmethod
    def create(
        hass: HomeAssistant, entity_registry: EntityRegistry, price: float = 123
    ):
        """Create a correct price entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_GENERIC,
            unique_id="price_template_sensor",
        )
        MockPriceEntityGeneric.set_state(hass, None, None, price)

    @staticmethod
    def set_state(
        hass: HomeAssistant,
        new_raw_today: list | None,
        new_raw_tomorrow: list | None,
        new_price: float | str | None = None,
    ) -> None:
        """Set state of MockPriceEntityGeneric"""

        # Find current price
        if new_price is None:
            new_price = "unavailable"
            price_format = PriceFormat(PLATFORM_GENERIC)
            if new_raw_today and (
                price := Raw(new_raw_today, price_format).get_value(dt_util.now())
            ):
                new_price = price
            if new_raw_tomorrow and (
                price := Raw(new_raw_tomorrow, price_format).get_value(dt_util.now())
            ):
                new_price = price

        # Set state
        hass.states.async_set(
            "sensor.generic_price_template_sensor",
            f"{new_price}",
            {
                "prices_today": new_raw_today,
                "prices_tomorrow": new_raw_tomorrow,
            },
        )


class MockPriceEntityGESpot:
    """Mockup for price entity GE-Spot"""

    @staticmethod
    def create(
        hass: HomeAssistant, entity_registry: EntityRegistry, price: float = 123
    ):
        """Create a correct price entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_GESPOT,
            unique_id="gespot_current_price_se4",
        )
        MockPriceEntityGESpot.set_state(hass, None, None, price)

    @staticmethod
    def set_state(
        hass: HomeAssistant,
        new_raw_today: list | None,
        new_raw_tomorrow: list | None,
        new_price: float | str | None = None,
    ) -> None:
        """Set state of MockPriceEntityGESpot"""

        # Find current price
        if new_price is None:
            new_price = "unavailable"
            price_format = PriceFormat(PLATFORM_GESPOT)
            if new_raw_today and (
                price := Raw(new_raw_today, price_format).get_value(dt_util.now())
            ):
                new_price = price
            if new_raw_tomorrow and (
                price := Raw(new_raw_tomorrow, price_format).get_value(dt_util.now())
            ):
                new_price = price

        # Set state
        hass.states.async_set(
            "sensor.gespot_current_price_se4",
            f"{new_price}",
            {
                "current_price": new_price,
                "raw_today": new_raw_today,
                "raw_tomorrow": new_raw_tomorrow,
            },
        )


class MockSOCEntity:
    """Mockup for SOC entity"""

    @staticmethod
    def create(hass: HomeAssistant, entity_registry: EntityRegistry, value: str = "55"):
        """Create a correct soc entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_VW,
            unique_id="state_of_charge",
        )
        MockSOCEntity.set_state(hass, value)

    @staticmethod
    def set_state(hass: HomeAssistant, new_state: str):
        """Set state"""
        hass.states.async_set(
            "sensor.volkswagen_we_connect_id_state_of_charge", new_state
        )


class MockTargetSOCEntity:
    """Mockup for SOC entity"""

    @staticmethod
    def create(hass: HomeAssistant, entity_registry: EntityRegistry, value: str = "80"):
        """Create a correct target soc entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_VW,
            unique_id="target_state_of_charge",
        )
        MockTargetSOCEntity.set_state(hass, value)

    @staticmethod
    def set_state(hass: HomeAssistant, new_state: str):
        """Set state"""
        hass.states.async_set(
            "sensor.volkswagen_we_connect_id_target_state_of_charge", new_state
        )


class MockChargerEntity:
    """Mockup for charger entity"""

    @staticmethod
    def create(
        hass: HomeAssistant, entity_registry: EntityRegistry, value: str = STATE_OFF
    ):
        """Create a correct charge control entity"""
        entity_registry.async_get_or_create(
            domain=SWITCH,
            platform=PLATFORM_OCPP,
            unique_id="charge_control",
        )
        MockChargerEntity.set_state(hass, value)

    @staticmethod
    def set_state(hass: HomeAssistant, new_state: str):
        """Set state"""
        hass.states.async_set("switch.ocpp_charge_control", new_state)


class MockTeslaFleetSOCEntity:
    """Mockup for Tesla Fleet SOC entity"""

    @staticmethod
    def create(hass: HomeAssistant, entity_registry: EntityRegistry, value: str = "55"):
        """Create a correct Tesla Fleet SOC entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_TESLA_FLEET,
            unique_id="battery_level",
        )
        MockTeslaFleetSOCEntity.set_state(hass, value)

    @staticmethod
    def set_state(hass: HomeAssistant, new_state: str):
        """Set state"""
        hass.states.async_set(
            "sensor.tesla_fleet_battery_level", new_state
        )


class MockTeslaFleetTargetSOCEntity:
    """Mockup for Tesla Fleet Target SOC (Charge Limit) entity"""

    @staticmethod
    def create(hass: HomeAssistant, entity_registry: EntityRegistry, value: str = "80"):
        """Create a correct Tesla Fleet target SOC entity"""
        entity_registry.async_get_or_create(
            domain=SENSOR,
            platform=PLATFORM_TESLA_FLEET,
            unique_id="charge_limit",
        )
        MockTeslaFleetTargetSOCEntity.set_state(hass, value)

    @staticmethod
    def set_state(hass: HomeAssistant, new_state: str):
        """Set state"""
        hass.states.async_set(
            "sensor.tesla_fleet_charge_limit", new_state
        )
