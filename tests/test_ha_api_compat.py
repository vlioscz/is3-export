"""Home Assistant API names that changed under the integration.

Both checks run against whichever Home Assistant is installed, so CI on the
oldest supported release and a run on a current one each prove their half.
"""

from __future__ import annotations

import inspect
from types import SimpleNamespace

from homeassistant.components.climate import ClimateEntity
from homeassistant.helpers.device_registry import DeviceRegistry

from custom_components.is3_export import entity as entity_module
from custom_components.is3_export.climate import Is3Climate

_COORDINATOR = SimpleNamespace(
    unit_device_id="0123456789abcdef", config_entry=SimpleNamespace(entry_id="entry1")
)


def test_the_parent_is_named_the_way_this_release_takes_it() -> None:
    """via_device_id from 2026.8 (via_device is reported, then removed in
    2027.8); via_device before, which does not know the other."""
    accepted = inspect.signature(DeviceRegistry.async_get_or_create).parameters

    fields = entity_module.parent_device(_COORDINATOR)

    assert set(fields) <= set(accepted), f"{fields} is not what {list(accepted)} takes"


def test_the_parent_by_id_and_by_identifier(monkeypatch) -> None:
    monkeypatch.setattr(entity_module, "VIA_DEVICE_ID", True)
    assert entity_module.parent_device(_COORDINATOR) == {
        "via_device_id": "0123456789abcdef"
    }
    monkeypatch.setattr(entity_module, "VIA_DEVICE_ID", False)
    assert entity_module.parent_device(_COORDINATOR) == {"via_device": ("is3_export", "entry1")}


def test_the_climate_provides_the_native_temperature_names() -> None:
    """Providing them is what keeps 2026.11 from reporting the class (it
    reports one that has only the old names, and from 2027.11 ignores them)."""
    own = vars(Is3Climate)
    for name in ("native_current_temperature", "native_target_temperature"):
        assert isinstance(own.get(name), property), name
    assert "_attr_native_temperature_unit" in own


def test_the_climate_still_answers_the_old_names() -> None:
    """A release before 2026.11 reads only these."""
    own = vars(Is3Climate)
    for name in ("current_temperature", "target_temperature"):
        assert isinstance(own.get(name), property), name
    assert "_attr_temperature_unit" in own


def test_the_unit_this_release_reads_is_celsius() -> None:
    zone = Is3Climate.__new__(Is3Climate)
    if hasattr(ClimateEntity, "native_temperature_unit"):
        assert zone.native_temperature_unit == "°C"
    else:
        assert zone.temperature_unit == "°C"
