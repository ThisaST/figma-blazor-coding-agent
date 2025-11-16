"""Component mapper for mapping Figma components to Blazor components."""

import logging
from typing import List, Optional, Dict, Any

from figma_to_blazor_agent.extraction.models import FigmaComponent
from figma_to_blazor_agent.mapping.models import (
    ComponentMapping,
    ComponentMappingRule,
    MappingRules,
    MappingReport,
    MappingStatus,
    PropertyMapping,
    StyleMapping,
)

logger = logging.getLogger(__name__)


class ComponentMapper:
    """Maps Figma components to Blazor components using configurable rules."""
    
    def __init__(self, rules: MappingRules, auto_map_by_name: bool = True):
        """
        Initialize the component mapper.
        
        Args:
            rules: Mapping rules to use for component mapping
            auto_map_by_name: Enable automatic mapping by component name matching
        """
        self.rules = rules
        self.auto_map_by_name = auto_map_by_name
        logger.info(
            f"ComponentMapper initialized with {len(rules.mappings)} rules, "
            f"auto_map_by_name={auto_map_by_name}"
        )
    
    def map_components(
        self,
        figma_components: List[FigmaComponent]
    ) -> MappingReport:
        """
        Map multiple Figma components to Blazor components.
        
        Args:
            figma_components: List of Figma components to map
            
        Returns:
            MappingReport with results of the mapping operation
        """
        logger.info(f"Starting batch mapping of {len(figma_components)} components")
        
        report = MappingReport(
            total_components=len(figma_components),
            fully_mapped_count=0,
            partially_mapped_count=0,
            unmapped_count=0
        )
        
        for component in figma_components:
            try:
                mapping = self.map_single_component(component)
                report.add_mapping(mapping)
                
                # Log mapping result
                status_msg = f"Component '{component.name}' -> {mapping.mapping_status.value}"
                if mapping.mapping_status == MappingStatus.FULLY_MAPPED:
                    logger.info(status_msg)
                elif mapping.mapping_status == MappingStatus.PARTIALLY_MAPPED:
                    logger.warning(
                        f"{status_msg} (unmapped: {len(mapping.unmapped_properties)} properties, "
                        f"{len(mapping.unmapped_styles)} styles)"
                    )
                else:
                    logger.warning(status_msg)
                    
            except Exception as e:
                error_msg = f"Failed to map component '{component.name}': {str(e)}"
                logger.error(error_msg, exc_info=True)
                report.add_error(error_msg)
                
                # Create an unmapped entry for this component
                unmapped = ComponentMapping(
                    source_component=component,
                    target_blazor_component="",
                    mud_blazor_base="",
                    mapping_status=MappingStatus.UNMAPPED
                )
                unmapped.add_note(f"Mapping failed: {str(e)}")
                report.add_mapping(unmapped)
        
        logger.info(
            f"Batch mapping complete: {report.fully_mapped_count} fully mapped, "
            f"{report.partially_mapped_count} partially mapped, "
            f"{report.unmapped_count} unmapped"
        )
        
        return report
    
    def map_single_component(
        self,
        figma_component: FigmaComponent
    ) -> ComponentMapping:
        """
        Map a single Figma component to a Blazor component.
        
        Args:
            figma_component: Figma component to map
            
        Returns:
            ComponentMapping with the mapping result
        """
        logger.debug(f"Mapping component: {figma_component.name} (type: {figma_component.type})")
        
        # Find matching rule
        rule = self.rules.find_rule(figma_component)
        
        if rule:
            logger.debug(f"Found matching rule: {rule.figma_type} -> {rule.blazor_component}")
            return self._map_with_rule(figma_component, rule)
        
        # Try auto-mapping by name if enabled
        if self.auto_map_by_name:
            logger.debug("No rule found, attempting auto-mapping by name")
            return self._auto_map_by_name(figma_component)
        
        # No mapping found
        logger.warning(f"No mapping found for component: {figma_component.name}")
        mapping = ComponentMapping(
            source_component=figma_component,
            target_blazor_component="",
            mud_blazor_base="",
            mapping_status=MappingStatus.UNMAPPED
        )
        mapping.add_note("No matching rule found and auto-mapping is disabled")
        
        return mapping
    
    def _map_with_rule(
        self,
        figma_component: FigmaComponent,
        rule: ComponentMappingRule
    ) -> ComponentMapping:
        """
        Map a component using a specific rule.
        
        Args:
            figma_component: Figma component to map
            rule: Mapping rule to apply
            
        Returns:
            ComponentMapping with the mapping result
        """
        mapping = ComponentMapping(
            source_component=figma_component,
            target_blazor_component=rule.blazor_component,
            mud_blazor_base=rule.mud_blazor_base
        )
        
        # Map properties
        mapped_props = set()
        for figma_prop, blazor_param in rule.property_mappings.items():
            if figma_prop in figma_component.properties:
                mapping.add_property_mapping(figma_prop, blazor_param)
                mapped_props.add(figma_prop)
                logger.debug(f"  Property mapped: {figma_prop} -> {blazor_param}")
        
        # Track unmapped properties
        for prop_name in figma_component.properties.keys():
            if prop_name not in mapped_props:
                mapping.add_unmapped_property(prop_name)
                logger.debug(f"  Property unmapped: {prop_name}")
        
        # Map styles
        mapped_styles = set()
        style_dict = self._get_style_dict(figma_component)
        
        for figma_style, css_prop in rule.style_mappings.items():
            if figma_style in style_dict:
                mapping.add_style_mapping(figma_style, css_prop)
                mapped_styles.add(figma_style)
                logger.debug(f"  Style mapped: {figma_style} -> {css_prop}")
        
        # Track unmapped styles
        for style_name in style_dict.keys():
            if style_name not in mapped_styles:
                mapping.add_unmapped_style(style_name)
                logger.debug(f"  Style unmapped: {style_name}")
        
        # Add note about the rule used
        mapping.add_note(f"Mapped using rule: {rule.figma_type}")
        if rule.description:
            mapping.add_note(rule.description)
        
        return mapping
    
    def _auto_map_by_name(
        self,
        figma_component: FigmaComponent
    ) -> ComponentMapping:
        """
        Attempt to automatically map a component by name matching.
        
        Args:
            figma_component: Figma component to map
            
        Returns:
            ComponentMapping with the auto-mapping result
        """
        # Clean up the component name for Blazor
        blazor_name = self._sanitize_component_name(figma_component.name)
        
        # Try to infer MudBlazor base component
        mud_base = self._infer_mud_blazor_base(figma_component)
        
        mapping = ComponentMapping(
            source_component=figma_component,
            target_blazor_component=blazor_name,
            mud_blazor_base=mud_base
        )
        
        # Auto-map properties using default mappings
        mapped_props = set()
        for prop_name, prop_value in figma_component.properties.items():
            # Try to find a default mapping
            blazor_param = self._find_default_mapping(prop_name)
            if blazor_param:
                mapping.add_property_mapping(prop_name, blazor_param)
                mapped_props.add(prop_name)
            else:
                # Try direct name mapping (capitalize first letter)
                blazor_param = self._to_pascal_case(prop_name)
                mapping.add_property_mapping(prop_name, blazor_param)
                mapped_props.add(prop_name)
        
        # Auto-map styles
        style_dict = self._get_style_dict(figma_component)
        for style_name, style_value in style_dict.items():
            css_prop = self._to_kebab_case(style_name)
            mapping.add_style_mapping(style_name, css_prop)
        
        mapping.add_note("Auto-mapped by name (no explicit rule)")
        logger.debug(f"Auto-mapped: {figma_component.name} -> {blazor_name} (base: {mud_base})")
        
        return mapping
    
    def _get_style_dict(self, figma_component: FigmaComponent) -> Dict[str, Any]:
        """
        Extract style properties as a dictionary.
        
        Args:
            figma_component: Figma component
            
        Returns:
            Dictionary of style properties
        """
        styles = {}
        style_props = figma_component.styles
        
        if style_props.background_color:
            styles["backgroundColor"] = style_props.background_color
        if style_props.text_color:
            styles["textColor"] = style_props.text_color
        if style_props.border_color:
            styles["borderColor"] = style_props.border_color
        if style_props.border_width is not None:
            styles["borderWidth"] = style_props.border_width
        if style_props.border_radius is not None:
            styles["borderRadius"] = style_props.border_radius
        if style_props.padding:
            styles["padding"] = style_props.padding
        if style_props.margin:
            styles["margin"] = style_props.margin
        if style_props.font_family:
            styles["fontFamily"] = style_props.font_family
        if style_props.font_size is not None:
            styles["fontSize"] = style_props.font_size
        if style_props.font_weight:
            styles["fontWeight"] = style_props.font_weight
        if style_props.opacity is not None:
            styles["opacity"] = style_props.opacity
        if style_props.shadow:
            styles["shadow"] = style_props.shadow
        
        # Include raw styles
        styles.update(style_props.raw_styles)
        
        return styles
    
    def _find_default_mapping(self, property_name: str) -> Optional[str]:
        """
        Find a default mapping for a property name.
        
        Args:
            property_name: Property name to map
            
        Returns:
            Blazor parameter name or None
        """
        # Check default mappings
        for pattern, blazor_param in self.rules.default_mappings.items():
            if pattern.lower() in property_name.lower():
                return blazor_param
        
        return None
    
    def _sanitize_component_name(self, name: str) -> str:
        """
        Sanitize a Figma component name for use as a Blazor component name.
        
        Args:
            name: Original component name
            
        Returns:
            Sanitized component name in PascalCase
        """
        # Remove special characters and split on spaces/underscores
        parts = name.replace("-", " ").replace("_", " ").split()
        
        # Capitalize each part and join
        return "".join(part.capitalize() for part in parts if part)
    
    def _infer_mud_blazor_base(self, figma_component: FigmaComponent) -> str:
        """
        Infer the MudBlazor base component from the Figma component type/name.
        
        Args:
            figma_component: Figma component
            
        Returns:
            Inferred MudBlazor component name
        """
        name_lower = figma_component.name.lower()
        type_lower = figma_component.type.lower()
        
        # Common component type mappings
        if "button" in name_lower or "button" in type_lower:
            return "MudButton"
        elif "input" in name_lower or "textfield" in name_lower:
            return "MudTextField"
        elif "card" in name_lower or "card" in type_lower:
            return "MudCard"
        elif "dialog" in name_lower or "modal" in name_lower:
            return "MudDialog"
        elif "table" in name_lower or "datagrid" in name_lower:
            return "MudTable"
        elif "select" in name_lower or "dropdown" in name_lower:
            return "MudSelect"
        elif "checkbox" in name_lower:
            return "MudCheckBox"
        elif "radio" in name_lower:
            return "MudRadio"
        elif "switch" in name_lower or "toggle" in name_lower:
            return "MudSwitch"
        elif "chip" in name_lower or "tag" in name_lower:
            return "MudChip"
        elif "alert" in name_lower or "notification" in name_lower:
            return "MudAlert"
        elif "progress" in name_lower or "loader" in name_lower:
            return "MudProgressCircular"
        elif "icon" in name_lower:
            return "MudIcon"
        elif "text" in name_lower or "typography" in name_lower:
            return "MudText"
        else:
            # Default to a generic container
            return "MudPaper"
    
    def _to_pascal_case(self, text: str) -> str:
        """
        Convert text to PascalCase.
        
        Args:
            text: Text to convert
            
        Returns:
            PascalCase version of the text
        """
        # Split on underscores, hyphens, and spaces
        parts = text.replace("_", " ").replace("-", " ").split()
        return "".join(part.capitalize() for part in parts if part)
    
    def _to_kebab_case(self, text: str) -> str:
        """
        Convert text to kebab-case for CSS properties.
        
        Args:
            text: Text to convert
            
        Returns:
            kebab-case version of the text
        """
        # Insert hyphens before capital letters and convert to lowercase
        result = []
        for i, char in enumerate(text):
            if char.isupper() and i > 0:
                result.append("-")
            result.append(char.lower())
        
        return "".join(result)
