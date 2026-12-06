"""Weather response, date selection and option regressions."""
import asyncio
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock
from datetime import datetime, timezone
from custom_components.sunniest_day import config_flow as f
from custom_components.sunniest_day.coordinator import calculate_best_day, _float_from_forecast


def test_weather_setup():
    asyncio.run(check_weather())


async def check_weather():
    flow = f.SunnyDayConfigFlow()
    flow.hass = Mock()
    call = flow.hass.services.async_call = AsyncMock()
    flow.async_set_unique_id = AsyncMock()
    flow._abort_if_unique_id_configured = Mock()
    flow.async_show_form = flow.async_create_entry = lambda **kw: kw
    assert (await flow.async_step_user())["step_id"] == "user"
    weather = "weather.house"
    data = {f.CONF_WEATHER_ENTITY: weather}
    call.side_effect = f.HomeAssistantError("offline")
    assert (await flow.async_step_user(data))["errors"]["base"] == "cannot_connect"
    call.side_effect = None
    for payload in (None, {}, {weather: None}, {weather: {"forecast": [None, {}, {"datetime": "not-a-date"}]}}):
        call.return_value = payload
        assert (await flow.async_step_user(data))["errors"]["base"] == "no_forecast"
    call.return_value = {weather: {"forecast": [{"datetime": "2026-12-08T12:00:00Z"}]}}
    assert (await flow.async_step_user(data))["data"] == data
    flow.async_set_unique_id.assert_awaited_with(weather)
    opt = flow.async_get_options_flow(SimpleNamespace(data=data, options={}))
    opt.async_show_form = opt.async_create_entry = flow.async_show_form
    assert "data_schema" in await opt.async_step_init()
    assert (await opt.async_step_init({}))["data"] == {}


def test_past_forecasts_and_invalid_measurements():
    assert _float_from_forecast({"uv": "NaN", "fallback": 4}, "uv", "fallback") == 4
    past = {"datetime": "2026-12-01T12:00:00Z", "condition": "sunny"}
    future = {"datetime": "2026-12-08T12:00:00Z", "condition": "cloudy"}
    best = calculate_best_day([past, future], {**f.DEFAULTS, f.CONF_LOOKAHEAD_DAYS: 1}, datetime(2026, 12, 6, tzinfo=timezone.utc))
    assert best.forecast == future
