"""Readings below zero, from the wire to what Home Assistant shows.

The unit sends values as signed 32-bit integers and marks "no value" with the
top of that range.  Until 0.2.9 the marker test masked the value first, which
put every negative number above the threshold: an outdoor sensor at -3.71
degrees read as unavailable all winter.
"""

from __future__ import annotations

import struct
from types import SimpleNamespace

from custom_components.is3_export import protocol as proto

OUTDOOR = 0x0105001E


def _reply(*raw: int) -> proto.Packet:
    data = bytes((len(raw),)) + b"".join(struct.pack(">i", r) for r in raw)
    return proto.Packet(b"", 0, 0, proto.ADDR_CU_ACK, proto.T_GET, 1, 0, data, True)


def test_a_reading_below_zero_is_a_value_not_a_marker() -> None:
    keys = [OUTDOOR, 0x0105001A, 0x01050001, 0x01050002, 0x01050003, 0x01050004]
    values = proto.parse_values(
        _reply(-371, -1, 0x7FFFFFEF, 0x7FFFFFF0, 0x7FFFFFFF, -(2**31)), keys
    )

    # Stored as two's complement, the form the entities turn back into signed.
    assert values[OUTDOOR] == (-371) & 0xFFFFFFFF
    assert values[0x0105001A] == 0xFFFFFFFF
    assert values[0x01050001] == 0x7FFFFFEF, "just below the markers is a value"
    assert values[0x01050002] is None, "the markers start here"
    assert values[0x01050003] is None, "and end at the top of the signed range"
    assert values[0x01050004] == 0x80000000, "the bottom of the range is a value"


def test_every_marker_and_the_values_around_them() -> None:
    """The cases suggested in the report on GitHub (issue 1)."""
    for raw in range(0x7FFFFFF0, 0x80000000):
        assert proto.clean_value(raw) is None, hex(raw)
    for raw in (-(2**31), -128, -1, 0, 1, 2350, 0x7FFFFFEF):
        assert proto.clean_value(raw) == raw & 0xFFFFFFFF, raw


def test_a_pushed_reading_below_zero_is_a_value() -> None:
    data = b"\x01" + struct.pack(">I", OUTDOOR) + struct.pack(">i", -371)
    assert list(proto.iter_events(data)) == [(OUTDOOR, (-371) & 0xFFFFFFFF)]


def test_a_marker_is_recognised_whichever_way_it_is_handed_over() -> None:
    """Signed as the wire decodes it, or already unsigned."""
    assert proto.clean_value(0x7FFFFFFC) is None
    assert proto.clean_value(-371) == proto.clean_value((-371) & 0xFFFFFFFF)


def test_the_sensor_shows_the_temperature_below_zero() -> None:
    from custom_components.is3_export.sensor import Is3Sensor

    sensor = Is3Sensor.__new__(Is3Sensor)
    sensor.entry = SimpleNamespace(address=OUTDOOR)
    sensor.coordinator = SimpleNamespace(values={OUTDOOR: proto.clean_value(-371)})
    sensor._scale = 100

    assert sensor.native_value == -3.71


def test_the_heating_zone_shows_a_temperature_below_zero() -> None:
    from custom_components.is3_export.climate import Is3Climate

    zone = Is3Climate.__new__(Is3Climate)
    zone.controller = SimpleNamespace(actual=OUTDOOR)
    zone.coordinator = SimpleNamespace(values={OUTDOOR: proto.clean_value(-50)})

    assert zone.native_current_temperature == -0.5
    assert zone.current_temperature == -0.5, "and so does the name older HA reads"


def test_diagnostics_show_the_reading_signed() -> None:
    """Somebody comparing it with the unit's own tools must see -371."""
    from custom_components.is3_export.diagnostics import _entry_diagnostics
    from custom_components.is3_export.export import Is3Entry

    entry = Is3Entry(name="TIN", address=OUTDOOR, hw_id="IM3-80B_TIN_000001", unit="°C")

    assert _entry_diagnostics(entry, {OUTDOOR: proto.clean_value(-371)})["value"] == -371
    assert _entry_diagnostics(entry, {OUTDOOR: 2350})["value"] == 2350
    assert _entry_diagnostics(entry, {})["value"] is None
