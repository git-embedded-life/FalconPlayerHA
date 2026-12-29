"""Binary sensor platform for Falcon Player."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import FalconPlayerConfigEntry
from .coordinator import FalconPlayerData, FalconPlayerDataUpdateCoordinator
from .entity import FalconPlayerEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class FalconPlayerBinarySensorDescription(BinarySensorEntityDescription):
    """Describe a Falcon Player binary sensor entity."""

    value_fn: Callable[[FalconPlayerData], bool]


BINARY_SENSOR_DESCRIPTIONS: tuple[FalconPlayerBinarySensorDescription, ...] = (
    FalconPlayerBinarySensorDescription(
        key="fppd_running",
        translation_key="fppd_running",
        device_class=BinarySensorDeviceClass.RUNNING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.is_fppd_running,
    ),
    FalconPlayerBinarySensorDescription(
        key="scheduler_enabled",
        translation_key="scheduler_enabled",
        icon="mdi:calendar-check",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.scheduler_enabled,
    ),
    FalconPlayerBinarySensorDescription(
        key="power_issue",
        translation_key="power_issue",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.power_bad,
    ),
    FalconPlayerBinarySensorDescription(
        key="restart_required",
        translation_key="restart_required",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.restart_required,
    ),
    FalconPlayerBinarySensorDescription(
        key="global_pause",
        translation_key="global_pause",
        icon="mdi:pause-circle-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.global_pause_active,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FalconPlayerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Falcon Player binary sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        FalconPlayerBinarySensor(coordinator, desc)
        for desc in BINARY_SENSOR_DESCRIPTIONS
    )


class FalconPlayerBinarySensor(FalconPlayerEntity, BinarySensorEntity):
    """Representation of a Falcon Player binary sensor."""

    entity_description: FalconPlayerBinarySensorDescription

    def __init__(
        self,
        coordinator: FalconPlayerDataUpdateCoordinator,
        description: FalconPlayerBinarySensorDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        """Return true if the binary sensor is on."""
        return self.entity_description.value_fn(self.coordinator.data)
