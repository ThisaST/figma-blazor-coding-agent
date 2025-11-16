"""Data models for component mapping."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum

from figma_to_blazor_agent.extraction.models import FigmaComponent


class MappingStatus(str, Enum):
    """Status of component mapping."""
    FULLY_MAPPED = "fully_mapped"
    PARTIALLY_MAPPED = "partially_mapped"
    UNMAPPED = "unmapped"


@dataclass
class PropertyMapping:
    """Mapping between a Figma property and a Blazor component parameter."""
    figma_property: str
    blazor_parameter: str
    value_transform: Optional[str] = None  # Optional transformation function name
    is_mapped: bool = True
    notes: Optional[str] = None
    
    def __repr__(self) -> str:
        """String representation of property mapping."""
        return f"{self.figma_property} -> {self.blazor_parameter}"


@dataclass
class StyleMapping:
    """Mapping between Figma styles and Blazor/CSS properties."""
    figma_style: str
    css_property: str
    blazor_parameter: Optional[str] = None  # If style maps to a component parameter
    value_transform: Optional[str] = None
    is_mapped: bool = True
    
    def __repr__(self) -> str:
        """String representation of style mapping."""
        if self.blazor_parameter:
            return f"{self.figma_style} -> {self.blazor_parameter} ({self.css_property})"
        return f"{self.figma_style} -> {self.css_property}"


@dataclass
class ComponentMappingRule:
    """Rule for mapping a Figma component type to a Blazor component."""
    figma_type: str
    blazor_component: str
    mud_blazor_base: str
    property_mappings: Dict[str, str] = field(default_factory=dict)
    style_mappings: Dict[str, str] = field(default_factory=dict)
    description: Optional[str] = None
    priority: int = 0  # Higher priority rules are checked first
    
    def matches(self, figma_component: FigmaComponent) -> bool:
        """Check if this rule matches the given Figma component."""
        # Exact match on type
        if self.figma_type == figma_component.type:
            return True
        
        # Check if component name contains the type (case-insensitive)
        if self.figma_type.lower() in figma_component.name.lower():
            return True
        
        return False


@dataclass
class MappingRules:
    """Collection of mapping rules for components."""
    mappings: List[ComponentMappingRule] = field(default_factory=list)
    default_mappings: Dict[str, str] = field(default_factory=dict)
    
    def find_rule(self, figma_component: FigmaComponent) -> Optional[ComponentMappingRule]:
        """Find the first matching rule for a Figma component."""
        # Sort by priority (descending)
        sorted_rules = sorted(self.mappings, key=lambda r: r.priority, reverse=True)
        
        for rule in sorted_rules:
            if rule.matches(figma_component):
                return rule
        
        return None
    
    def add_rule(self, rule: ComponentMappingRule) -> None:
        """Add a mapping rule."""
        self.mappings.append(rule)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MappingRules":
        """Create MappingRules from dictionary."""
        rules = cls()
        
        # Load mapping rules
        for mapping_data in data.get("mappings", []):
            rule = ComponentMappingRule(
                figma_type=mapping_data["figmaType"],
                blazor_component=mapping_data["blazorComponent"],
                mud_blazor_base=mapping_data["mudBlazorBase"],
                property_mappings=mapping_data.get("propertyMappings", {}),
                style_mappings=mapping_data.get("styleMappings", {}),
                description=mapping_data.get("description"),
                priority=mapping_data.get("priority", 0)
            )
            rules.add_rule(rule)
        
        # Load default mappings
        rules.default_mappings = data.get("defaultMappings", {})
        
        return rules
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "mappings": [
                {
                    "figmaType": rule.figma_type,
                    "blazorComponent": rule.blazor_component,
                    "mudBlazorBase": rule.mud_blazor_base,
                    "propertyMappings": rule.property_mappings,
                    "styleMappings": rule.style_mappings,
                    "description": rule.description,
                    "priority": rule.priority
                }
                for rule in self.mappings
            ],
            "defaultMappings": self.default_mappings
        }


@dataclass
class ComponentMapping:
    """Result of mapping a Figma component to a Blazor component."""
    source_component: FigmaComponent
    target_blazor_component: str
    mud_blazor_base: str
    property_mappings: Dict[str, PropertyMapping] = field(default_factory=dict)
    style_mappings: Dict[str, StyleMapping] = field(default_factory=dict)
    is_fully_mapped: bool = False
    unmapped_properties: List[str] = field(default_factory=list)
    unmapped_styles: List[str] = field(default_factory=list)
    mapping_status: MappingStatus = MappingStatus.UNMAPPED
    notes: List[str] = field(default_factory=list)
    
    def __post_init__(self):
        """Calculate mapping status after initialization."""
        self._update_mapping_status()
    
    def _update_mapping_status(self) -> None:
        """Update the mapping status based on mapped/unmapped properties."""
        has_mapped = len(self.property_mappings) > 0 or len(self.style_mappings) > 0
        has_unmapped = len(self.unmapped_properties) > 0 or len(self.unmapped_styles) > 0
        
        if has_mapped and not has_unmapped:
            self.mapping_status = MappingStatus.FULLY_MAPPED
            self.is_fully_mapped = True
        elif has_mapped and has_unmapped:
            self.mapping_status = MappingStatus.PARTIALLY_MAPPED
            self.is_fully_mapped = False
        else:
            self.mapping_status = MappingStatus.UNMAPPED
            self.is_fully_mapped = False
    
    def add_property_mapping(self, figma_prop: str, blazor_param: str, 
                            value_transform: Optional[str] = None) -> None:
        """Add a property mapping."""
        self.property_mappings[figma_prop] = PropertyMapping(
            figma_property=figma_prop,
            blazor_parameter=blazor_param,
            value_transform=value_transform
        )
        self._update_mapping_status()
    
    def add_style_mapping(self, figma_style: str, css_property: str,
                         blazor_parameter: Optional[str] = None,
                         value_transform: Optional[str] = None) -> None:
        """Add a style mapping."""
        self.style_mappings[figma_style] = StyleMapping(
            figma_style=figma_style,
            css_property=css_property,
            blazor_parameter=blazor_parameter,
            value_transform=value_transform
        )
        self._update_mapping_status()
    
    def add_unmapped_property(self, property_name: str) -> None:
        """Mark a property as unmapped."""
        if property_name not in self.unmapped_properties:
            self.unmapped_properties.append(property_name)
        self._update_mapping_status()
    
    def add_unmapped_style(self, style_name: str) -> None:
        """Mark a style as unmapped."""
        if style_name not in self.unmapped_styles:
            self.unmapped_styles.append(style_name)
        self._update_mapping_status()
    
    def add_note(self, note: str) -> None:
        """Add a note about the mapping."""
        self.notes.append(note)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "sourceComponent": {
                "id": self.source_component.id,
                "name": self.source_component.name,
                "type": self.source_component.type
            },
            "targetBlazorComponent": self.target_blazor_component,
            "mudBlazorBase": self.mud_blazor_base,
            "propertyMappings": {
                k: {
                    "figmaProperty": v.figma_property,
                    "blazorParameter": v.blazor_parameter,
                    "valueTransform": v.value_transform
                }
                for k, v in self.property_mappings.items()
            },
            "styleMappings": {
                k: {
                    "figmaStyle": v.figma_style,
                    "cssProperty": v.css_property,
                    "blazorParameter": v.blazor_parameter,
                    "valueTransform": v.value_transform
                }
                for k, v in self.style_mappings.items()
            },
            "isFullyMapped": self.is_fully_mapped,
            "mappingStatus": self.mapping_status.value,
            "unmappedProperties": self.unmapped_properties,
            "unmappedStyles": self.unmapped_styles,
            "notes": self.notes
        }


@dataclass
class MappingReport:
    """Report of component mapping results."""
    total_components: int
    fully_mapped_count: int
    partially_mapped_count: int
    unmapped_count: int
    mappings: List[ComponentMapping] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    @property
    def success_rate(self) -> float:
        """Calculate the success rate (fully mapped / total)."""
        if self.total_components == 0:
            return 0.0
        return (self.fully_mapped_count / self.total_components) * 100
    
    @property
    def partial_success_rate(self) -> float:
        """Calculate partial success rate (fully + partially mapped / total)."""
        if self.total_components == 0:
            return 0.0
        return ((self.fully_mapped_count + self.partially_mapped_count) / 
                self.total_components) * 100
    
    def add_mapping(self, mapping: ComponentMapping) -> None:
        """Add a component mapping to the report."""
        self.mappings.append(mapping)
        
        # Update counts
        if mapping.mapping_status == MappingStatus.FULLY_MAPPED:
            self.fully_mapped_count += 1
        elif mapping.mapping_status == MappingStatus.PARTIALLY_MAPPED:
            self.partially_mapped_count += 1
        else:
            self.unmapped_count += 1
    
    def add_error(self, error: str) -> None:
        """Add an error to the report."""
        self.errors.append(error)
    
    def add_warning(self, warning: str) -> None:
        """Add a warning to the report."""
        self.warnings.append(warning)
    
    def get_fully_mapped(self) -> List[ComponentMapping]:
        """Get all fully mapped components."""
        return [m for m in self.mappings if m.mapping_status == MappingStatus.FULLY_MAPPED]
    
    def get_partially_mapped(self) -> List[ComponentMapping]:
        """Get all partially mapped components."""
        return [m for m in self.mappings if m.mapping_status == MappingStatus.PARTIALLY_MAPPED]
    
    def get_unmapped(self) -> List[ComponentMapping]:
        """Get all unmapped components."""
        return [m for m in self.mappings if m.mapping_status == MappingStatus.UNMAPPED]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "summary": {
                "totalComponents": self.total_components,
                "fullyMapped": self.fully_mapped_count,
                "partiallyMapped": self.partially_mapped_count,
                "unmapped": self.unmapped_count,
                "successRate": round(self.success_rate, 2),
                "partialSuccessRate": round(self.partial_success_rate, 2)
            },
            "mappings": [m.to_dict() for m in self.mappings],
            "errors": self.errors,
            "warnings": self.warnings
        }
    
    def __str__(self) -> str:
        """String representation of the report."""
        lines = [
            "=== Mapping Report ===",
            f"Total Components: {self.total_components}",
            f"Fully Mapped: {self.fully_mapped_count} ({self.success_rate:.1f}%)",
            f"Partially Mapped: {self.partially_mapped_count}",
            f"Unmapped: {self.unmapped_count}",
            ""
        ]
        
        if self.errors:
            lines.append("Errors:")
            for error in self.errors:
                lines.append(f"  - {error}")
            lines.append("")
        
        if self.warnings:
            lines.append("Warnings:")
            for warning in self.warnings:
                lines.append(f"  - {warning}")
            lines.append("")
        
        return "\n".join(lines)
