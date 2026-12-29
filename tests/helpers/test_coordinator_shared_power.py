"""Test shared power in ev_smart_charging/helpers/coordinator.py"""

from datetime import datetime

from homeassistant.util import dt as dt_util

from custom_components.ev_smart_charging.helpers.coordinator import (
    Scheduler,
    get_lowest_quarters,
    get_lowest_quarters_shared,
)
from custom_components.ev_smart_charging.helpers.raw import Raw
from tests.price import PRICE_20220930, PRICE_20221001


def get_raw_two_days() -> Raw:
    """Get two days of prices"""
    raw_two_days: Raw = Raw(PRICE_20220930)
    raw_two_days.extend(Raw(PRICE_20221001))
    return raw_two_days


def get_charged(lowest_quarters, raw_two_days, pct_per_hour, shared_quarters):
    """Get the SOC charged during the quarters"""
    raw = raw_two_days.get_raw()
    return sum(
        pct_per_hour / 4 / (1 + shared_quarters.get(raw[index]["start"], 0))
        for index in lowest_quarters
    )


def get_number_of_quarters(schedule_base) -> int:
    """Get the number of quarters in a base schedule"""
    return len([item for item in schedule_base if item["value"] is not None])


# pylint: disable=unused-argument
async def test_get_lowest_quarters_shared(hass, set_cet_timezone, freezer):
    """Test get_lowest_quarters_shared()"""

    freezer.move_to("2022-09-30T14:00:00+02:00")
    timezone = dt_util.get_time_zone("Europe/Stockholm")
    start = datetime(2022, 9, 30, 14, 0, tzinfo=timezone)
    ready = datetime(2022, 10, 1, 8, 0, tzinfo=timezone)
    raw_two_days = get_raw_two_days()
    raw = raw_two_days.get_raw()

    for continuous in [True, False]:
        # 6 %/h and 12 % to charge gives 8 quarters when charging alone.
        alone = get_lowest_quarters(start, ready, continuous, raw_two_days, 8)
        assert len(alone) == 8

        # No other charger is planned to charge. Same result as without sharing.
        assert (
            get_lowest_quarters_shared(
                start, ready, continuous, raw_two_days, 50, 62, 6.0, {}
            )
            == alone
        )

        # Nothing to charge.
        assert (
            get_lowest_quarters_shared(
                start, ready, continuous, raw_two_days, 62, 62, 6.0, {}
            )
            == []
        )

        # One other charger charges all the time. Half speed, twice the time.
        shared_quarters = {item["start"]: 1 for item in raw}
        shared = get_lowest_quarters_shared(
            start, ready, continuous, raw_two_days, 50, 62, 6.0, shared_quarters
        )
        assert shared == get_lowest_quarters(start, ready, continuous, raw_two_days, 16)

        # Two other chargers charge all the time. A third of the speed.
        shared_quarters = {item["start"]: 2 for item in raw}
        shared = get_lowest_quarters_shared(
            start, ready, continuous, raw_two_days, 50, 62, 6.0, shared_quarters
        )
        assert len(shared) == 24

        # One other charger charges during the quarters selected when charging alone.
        # Only those quarters give half the speed.
        shared_quarters = {raw[index]["start"]: 1 for index in alone}
        shared = get_lowest_quarters_shared(
            start, ready, continuous, raw_two_days, 50, 62, 6.0, shared_quarters
        )
        assert 8 < len(shared) <= 16
        assert get_charged(shared, raw_two_days, 6.0, shared_quarters) >= 12
        assert get_charged(shared, raw_two_days, 6.0, shared_quarters) < 12 + 6.0 / 4

        # One other charger charges during other quarters. No change.
        shared_quarters = {
            raw[index]["start"]: 1 for index in range(len(raw)) if index not in alone
        }
        if not continuous:
            assert (
                get_lowest_quarters_shared(
                    start, ready, continuous, raw_two_days, 50, 62, 6.0, shared_quarters
                )
                == alone
            )

    # Not enough time before the ready time. Use all available quarters.
    ready = datetime(2022, 9, 30, 16, 0, tzinfo=timezone)
    shared_quarters = {item["start"]: 1 for item in raw}
    shared = get_lowest_quarters_shared(
        start, ready, False, raw_two_days, 50, 62, 6.0, shared_quarters
    )
    assert shared == list(range(14 * 4, 16 * 4))

    # Never more than 24 hours
    ready = datetime(2022, 10, 1, 23, 0, tzinfo=timezone)
    shared = get_lowest_quarters_shared(
        start, ready, False, raw_two_days, 0, 100, 6.0, shared_quarters
    )
    assert len(shared) == 24 * 4


# pylint: disable=unused-argument
async def test_scheduler_shared(hass, set_cet_timezone, freezer):
    """Test Scheduler with shared power"""

    freezer.move_to("2022-09-30T14:00:00+02:00")
    timezone = dt_util.get_time_zone("Europe/Stockholm")
    raw_two_days = get_raw_two_days()

    params = {
        "ev_soc": 50,
        "ev_target_soc": 62,
        "min_soc": 56,
        "charging_pct_per_hour": 6.0,
        "start_quarter": datetime(2022, 9, 30, 14, 0, tzinfo=timezone),
        "ready_quarter": datetime(2022, 10, 1, 8, 0, tzinfo=timezone),
        "switch_active": True,
        "switch_apply_limit": False,
        "switch_continuous": False,
        "max_price": 0.0,
        "value_in_graph": 300,
    }

    # Without shared power
    scheduler = Scheduler()
    scheduler.create_base_schedule(params, raw_two_days)
    scheduler.get_schedule(params)
    assert scheduler.get_charging_number_of_quarters() == 8
    assert get_number_of_quarters(scheduler.schedule_base_min_soc) == 4

    # Shared power, but no other charger is planned to charge
    params["shared_quarters"] = {}
    scheduler = Scheduler()
    scheduler.create_base_schedule(params, raw_two_days)
    scheduler.get_schedule(params)
    assert scheduler.get_charging_number_of_quarters() == 8
    assert get_number_of_quarters(scheduler.schedule_base_min_soc) == 4

    # Shared power, and one other charger charges all the time
    params["shared_quarters"] = {item["start"]: 1 for item in raw_two_days.get_raw()}
    scheduler = Scheduler()
    scheduler.create_base_schedule(params, raw_two_days)
    scheduler.get_schedule(params)
    assert scheduler.get_charging_number_of_quarters() == 16
    assert get_number_of_quarters(scheduler.schedule_base_min_soc) == 8
