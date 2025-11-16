"""Component mapping module."""

from figma_to_blazor_agent.mapping.models import (
    MappingStatus,
    PropertyMapping,
    StyleMapping,
    ComponentMappingRule,
    MappingRules,
    ComponentMapping,
    MappingReport,
)
from figma_to_blazor_agent.mapping.mapper import ComponentMapper

__all__ = [
    "MappingStatus",
    "PropertyMapping",
    "StyleMapping",
    "ComponentMappingRule",
    "MappingRules",
    "ComponentMapping",
    "MappingReport",
    "ComponentMapper",
]
