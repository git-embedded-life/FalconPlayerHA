"""Sensor platform for Falcon Player."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UnitOfInformation,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import FalconPlayerConfigEntry
from .coordinator import FalconPlayerData, FalconPlayerDataUpdateCoordinator
from .entity import FalconPlayerEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class FalconPlayerSensorDescription(SensorEntityDescription):
    """Describe a Falcon Player sensor entity."""

    value_fn: Callable[[FalconPlayerData], Any]
    attrs_fn: Callable[[FalconPlayerData], dict[str, Any]] | None = None


SENSOR_DESCRIPTIONS: tuple[FalconPlayerSensorDescription, ...] = (
    FalconPlayerSensorDescription(
        key="status",
        translation_key="status",
        icon="mdi:state-machine",
        value_fn=lambda d: d.status_name,
    ),
    FalconPlayerSensorDescription(
        key="current_playlist",
        translation_key="current_playlist",
        icon="mdi:playlist-music",
        value_fn=lambda d: d.current_playlist_name,
        attrs_fn=lambda d: {
            "index": d.playlist_index,
            "count": d.playlist_count,
        },
    ),
    FalconPlayerSensorDescription(
        key="current_sequence",
        translation_key="current_sequence",
        icon="mdi:music-note",
        value_fn=lambda d: d.current_sequence,
    ),
    FalconPlayerSensorDescription(
        key="time_elapsed",
        translation_key="time_elapsed",
        icon="mdi:timer-play-outline",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda d: d.seconds_elapsed
        if d.status_name in ("playing", "paused")
        else None,
    ),
    FalconPlayerSensorDescription(
        key="time_remaining",
        translation_key="time_remaining",
        icon="mdi:timer-sand",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda d: d.seconds_remaining
        if d.status_name in ("playing", "paused")
        else None,
    ),
    FalconPlayerSensorDescription(
        key="next_playlist",
        translation_key="next_playlist",
        icon="mdi:playlist-plus",
        value_fn=lambda d: d.next_playlist_name,
        attrs_fn=lambda d: {"start_time": d.next_playlist_start_time},
    ),
    FalconPlayerSensorDescription(
        key="scheduler_status",
        translation_key="scheduler_status",
        icon="mdi:calendar-clock",
        value_fn=lambda d: d.scheduler_status,
        attrs_fn=lambda d: {"enabled": d.scheduler_enabled},
    ),
    FalconPlayerSensorDescription(
        key="mode",
        translation_key="mode",
        icon="mdi:chip",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.mode_name,
    ),
    FalconPlayerSensorDescription(
        key="cpu_temperature",
        translation_key="cpu_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.cpu_temperature,
    ),
    FalconPlayerSensorDescription(
        key="cpu_usage",
        translation_key="cpu_usage",
        icon="mdi:cpu-64-bit",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.cpu_usage,
    ),
    FalconPlayerSensorDescription(
        key="memory_usage",
        translation_key="memory_usage",
        icon="mdi:memory",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.memory_usage,
    ),
    FalconPlayerSensorDescription(
        key="media_disk_free",
        translation_key="media_disk_free",
        icon="mdi:harddisk",
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.media_disk_free_gib,
    ),
    FalconPlayerSensorDescription(
        key="uptime",
        translation_key="uptime",
        icon="mdi:clock-outline",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda d: d.uptime_seconds,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FalconPlayerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Falcon Player sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        FalconPlayerSensor(coordinator, desc) for desc in SENSOR_DESCRIPTIONS
    )


class FalconPlayerSensor(FalconPlayerEntity, SensorEntity):
    """Representation of a Falcon Player sensor."""

    entity_description: FalconPlayerSensorDescription

    def __init__(
        self,
        coordinator: FalconPlayerDataUpdateCoordinator,
        description: FalconPlayerSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the state of the sensor."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes if defined."""
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)
