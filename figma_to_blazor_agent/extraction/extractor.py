"""Design extractor for retrieving design data from Figma via MCP."""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from loguru import logger
import aiofiles

from .mcp_client import MCPClient, MCPToolError
from .models import (
    DesignData,
    DesignTokens,
    FigmaComponent,
    ColorToken,
    SpacingToken,
    TypographyToken,
    ShadowToken,
    RgbaColor,
    StyleProperties,
    DesignExtractionError,
    ValidationError,
)


class DesignExtractor:
    """
    Extracts design tokens and component specifications from Figma via MCP.
    """
    
    def __init__(self, mcp_client: MCPClient, cache_dir: Optional[str] = None):
        """
        Initialize design extractor.
        
        Args:
            mcp_client: MCP client for Figma communication
            cache_dir: Optional directory for caching extracted data
        """
        self.mcp_client = mcp_client
        self.cache_dir = Path(cache_dir) if cache_dir else Path(".figma_cache")
        self.cache_dir.mkdir(exist_ok=True)
    
    async def extract_design_data(
        self,
        figma_file_id: str,
        use_cache: bool = True
    ) -> DesignData:
        """
        Extract complete design data from Figma including tokens and components.
        
        Args:
            figma_file_id: Figma file identifier
            use_cache: Whether to use cached data if available
            
        Returns:
            Complete design data
            
        Raises:
            DesignExtractionError: If extraction fails
        """
        logger.info(f"Starting design data extraction for file: {figma_file_id}")
        start_time = datetime.now()
        
        # Check cache first
        if use_cache:
            cached_data = await self._load_from_cache(figma_file_id)
            if cached_data:
                logger.info("Using cached design data")
                return cached_data
        
        try:
            # Extract file metadata
            logger.debug("Fetching file metadata from Figma")
            file_data = await self.mcp_client.get_file(figma_file_id)
            file_name = file_data.get("name", "Unknown")
            
            logger.info(f"Extracting design data from file: {file_name}")
            
            # Extract design tokens
            logger.debug("Extracting design tokens")
            tokens = await self.extract_design_tokens(figma_file_id)
            logger.debug(
                f"Extracted {len(tokens.colors)} colors, "
                f"{len(tokens.spacing)} spacing, "
                f"{len(tokens.typography)} typography, "
                f"{len(tokens.shadows)} shadows"
            )
            
            # Extract components
            logger.debug("Extracting components")
            components = await self.extract_components(figma_file_id, file_data)
            logger.debug(f"Extracted {len(components)} components")
            
            # Create design data object
            design_data = DesignData(
                file_id=figma_file_id,
                file_name=file_name,
                extracted_at=datetime.now(),
                tokens=tokens,
                components=components,
                raw_data=file_data
            )
            
            # Validate extracted data
            logger.debug("Validating extracted design data")
            self._validate_design_data(design_data)
            
            # Cache the data
            logger.debug("Caching design data")
            await self._save_to_cache(design_data)
            
            duration = (datetime.now() - start_time).total_seconds()
            logger.info(
                f"Successfully extracted design data in {duration:.2f}s: "
                f"{len(components)} components, "
                f"{len(tokens.colors)} colors, "
                f"{len(tokens.spacing)} spacing tokens, "
                f"{len(tokens.typography)} typography tokens"
            )
            
            return design_data
            
        except MCPToolError as e:
            logger.error(f"MCP tool error during extraction: {str(e)}")
            raise DesignExtractionError(
                f"Failed to extract design data from Figma: {str(e)}"
            ) from e
        except Exception as e:
            logger.error(f"Unexpected error during extraction: {str(e)}", exc_info=True)
            raise DesignExtractionError(
                f"Unexpected error during design extraction: {str(e)}"
            ) from e

    async def extract_design_tokens(self, figma_file_id: str) -> DesignTokens:
        """
        Extract design tokens (colors, spacing, typography, shadows) from Figma.
        
        Args:
            figma_file_id: Figma file identifier
            
        Returns:
            Design tokens collection
            
        Raises:
            DesignExtractionError: If extraction fails
        """
        logger.info("Extracting design tokens")
        
        try:
            tokens = DesignTokens()
            
            # Try to get variables (design tokens) - may not be available for all files
            variables_data = {}
            try:
                variables_data = await self.mcp_client.get_variables(figma_file_id)
            except Exception as e:
                logger.warning(f"Could not fetch variables (may not be available): {str(e)}")
            
            # Try to get styles
            styles_data = {}
            try:
                styles_data = await self.mcp_client.get_styles(figma_file_id)
            except Exception as e:
                logger.warning(f"Could not fetch styles: {str(e)}")
            
            # Parse color tokens
            tokens.colors = self._parse_color_tokens(variables_data, styles_data)
            
            # Parse spacing tokens
            tokens.spacing = self._parse_spacing_tokens(variables_data)
            
            # Parse typography tokens
            tokens.typography = self._parse_typography_tokens(styles_data)
            
            # Parse shadow tokens
            tokens.shadows = self._parse_shadow_tokens(styles_data)
            
            logger.info(
                f"Extracted {len(tokens.colors)} colors, "
                f"{len(tokens.spacing)} spacing values, "
                f"{len(tokens.typography)} typography styles, "
                f"{len(tokens.shadows)} shadows"
            )
            
            return tokens
            
        except MCPToolError as e:
            raise DesignExtractionError(
                f"Failed to extract design tokens: {str(e)}"
            ) from e
    
    async def extract_components(
        self, figma_file_id: str, file_data: Dict[str, Any]
    ) -> List[FigmaComponent]:
        """
        Extract component definitions and properties from Figma.
        
        Args:
            figma_file_id: Figma file identifier
            file_data: The file data from Figma API
            
        Returns:
            List of Figma components
            
        Raises:
            DesignExtractionError: If extraction fails
        """
        logger.info("Extracting components")
        
        try:
            # Parse components from the document tree
            document = file_data.get("document", {})
            components = []
            
            if document:
                components = self._extract_components_from_node(document)
            
            logger.info(f"Extracted {len(components)} components")
            
            return components
            
        except Exception as e:
            logger.warning(f"Failed to extract components: {str(e)}")
            return []
    
    def _extract_components_from_node(self, node: Dict[str, Any]) -> List[FigmaComponent]:
        """
        Recursively extract components from a Figma node.
        
        Args:
            node: Figma node to parse
            
        Returns:
            List of FigmaComponent objects
        """
        components = []
        
        # Check if this node is a component or component set
        node_type = node.get("type", "")
        
        if node_type in ["COMPONENT", "COMPONENT_SET"]:
            component = self._parse_component_node(node)
            if component:
                components.append(component)
        
        # Recursively check children
        children = node.get("children", [])
        for child in children:
            components.extend(self._extract_components_from_node(child))
        
        return components
    
    def _parse_component_node(self, node: Dict[str, Any]) -> Optional[FigmaComponent]:
        """
        Parse a single component node into a FigmaComponent.
        
        Args:
            node: Figma component node
            
        Returns:
            FigmaComponent or None if parsing fails
        """
        try:
            component_id = node.get("id", "")
            name = node.get("name", "")
            node_type = node.get("type", "")
            
            if not name or not component_id:
                return None
            
            # Extract properties
            properties = self._extract_node_properties(node)
            
            # Extract styles
            styles = self._extract_node_styles(node)
            
            # Create component
            component = FigmaComponent(
                id=component_id,
                name=name,
                type=node_type.lower(),
                properties=properties,
                description=node.get("description", ""),
                styles=styles
            )
            
            return component
            
        except Exception as e:
            logger.warning(f"Failed to parse component node {node.get('name', 'unknown')}: {str(e)}")
            return None
    
    def _extract_node_properties(self, node: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract properties from a Figma node.
        
        Args:
            node: Figma node
            
        Returns:
            Dictionary of properties
        """
        properties = {}
        
        # Basic dimensions
        bbox = node.get("absoluteBoundingBox", {})
        if bbox:
            properties["width"] = bbox.get("width", 0)
            properties["height"] = bbox.get("height", 0)
        
        # Component properties (for variants)
        comp_props = node.get("componentProperties", {})
        for prop_name, prop_data in comp_props.items():
            properties[prop_name] = {
                "type": prop_data.get("type"),
                "defaultValue": prop_data.get("defaultValue"),
                "variantOptions": prop_data.get("variantOptions", [])
            }
        
        # Extract text content if present
        text_content = self._extract_text_from_node(node)
        if text_content:
            properties["text"] = text_content
        
        # Layout properties
        layout_mode = node.get("layoutMode")
        if layout_mode:
            properties["layoutMode"] = layout_mode
            properties["itemSpacing"] = node.get("itemSpacing", 0)
            properties["paddingLeft"] = node.get("paddingLeft", 0)
            properties["paddingRight"] = node.get("paddingRight", 0)
            properties["paddingTop"] = node.get("paddingTop", 0)
            properties["paddingBottom"] = node.get("paddingBottom", 0)
        
        return properties
    
    def _extract_node_styles(self, node: Dict[str, Any]) -> StyleProperties:
        """
        Extract style properties from a Figma node.
        
        Args:
            node: Figma node
            
        Returns:
            StyleProperties object
        """
        # Extract fills (background)
        background_color = None
        fills = node.get("fills", [])
        if fills and len(fills) > 0:
            fill = fills[0]
            if fill.get("type") == "SOLID" and fill.get("visible", True):
                color = fill.get("color", {})
                background_color = RgbaColor(
                    r=int(color.get("r", 0) * 255),
                    g=int(color.get("g", 0) * 255),
                    b=int(color.get("b", 0) * 255),
                    a=color.get("a", 1.0)
                )
        
        # Extract strokes (border)
        border_color = None
        border_width = None
        strokes = node.get("strokes", [])
        if strokes and len(strokes) > 0:
            stroke = strokes[0]
            if stroke.get("visible", True):
                color = stroke.get("color", {})
                border_color = RgbaColor(
                    r=int(color.get("r", 0) * 255),
                    g=int(color.get("g", 0) * 255),
                    b=int(color.get("b", 0) * 255),
                    a=color.get("a", 1.0)
                )
                border_width = node.get("strokeWeight", 1)
        
        # Extract corner radius
        border_radius = node.get("cornerRadius")
        
        # Extract opacity
        opacity = node.get("opacity", 1.0)
        
        # Extract text styles if this is a text node
        font_family = None
        font_size = None
        font_weight = None
        text_color = None
        
        if node.get("type") == "TEXT":
            style = node.get("style", {})
            font_family = style.get("fontFamily")
            font_size = style.get("fontSize")
            font_weight = style.get("fontWeight")
            
            # Text color from fills
            if fills and len(fills) > 0:
                fill = fills[0]
                if fill.get("type") == "SOLID":
                    color = fill.get("color", {})
                    text_color = RgbaColor(
                        r=int(color.get("r", 0) * 255),
                        g=int(color.get("g", 0) * 255),
                        b=int(color.get("b", 0) * 255),
                        a=color.get("a", 1.0)
                    )
        
        # Extract effects (shadows)
        shadow = None
        effects = node.get("effects", [])
        for effect in effects:
            if effect.get("type") in ["DROP_SHADOW", "INNER_SHADOW"] and effect.get("visible", True):
                shadow = f"{effect.get('offset', {}).get('x', 0)}px {effect.get('offset', {}).get('y', 0)}px {effect.get('radius', 0)}px"
                break
        
        return StyleProperties(
            background_color=background_color,
            text_color=text_color,
            border_color=border_color,
            border_width=border_width,
            border_radius=border_radius,
            font_family=font_family,
            font_size=font_size,
            font_weight=font_weight,
            opacity=opacity,
            shadow=shadow,
            raw_styles={}
        )
    
    def _extract_text_from_node(self, node: Dict[str, Any]) -> Optional[str]:
        """
        Extract text content from a node and its children.
        
        Args:
            node: Figma node
            
        Returns:
            Text content or None
        """
        # If this is a text node
        if node.get("type") == "TEXT":
            return node.get("characters", "")
        
        # Check children for text
        children = node.get("children", [])
        for child in children:
            text = self._extract_text_from_node(child)
            if text:
                return text
        
        return None
    
    def _parse_color_tokens(
        self,
        variables_data: Dict[str, Any],
        styles_data: Dict[str, Any]
    ) -> Dict[str, ColorToken]:
        """Parse color tokens from variables and styles data."""
        colors = {}
        
        # Parse from variables
        if "variables" in variables_data:
            for var_id, var_data in variables_data.get("variables", {}).items():
                if var_data.get("resolvedType") == "COLOR":
                    name = var_data.get("name", var_id)
                    value = var_data.get("valuesByMode", {})
                    
                    # Get the first mode's value
                    if value:
                        color_value = next(iter(value.values()))
                        rgba = self._parse_rgba(color_value)
                        
                        colors[name] = ColorToken(
                            name=name,
                            hex_value=rgba.to_hex(),
                            rgba=rgba,
                            css_variable=f"--color-{self._to_css_name(name)}",
                            description=var_data.get("description")
                        )
        
        # Parse from styles
        if "styles" in styles_data:
            for style_id, style_data in styles_data.get("styles", {}).items():
                if style_data.get("styleType") == "FILL":
                    name = style_data.get("name", style_id)
                    fills = style_data.get("fills", [])
                    
                    if fills and fills[0].get("type") == "SOLID":
                        color_value = fills[0].get("color", {})
                        rgba = self._parse_rgba(color_value)
                        
                        colors[name] = ColorToken(
                            name=name,
                            hex_value=rgba.to_hex(),
                            rgba=rgba,
                            css_variable=f"--color-{self._to_css_name(name)}",
                            description=style_data.get("description")
                        )
        
        return colors
    
    def _parse_spacing_tokens(
        self,
        variables_data: Dict[str, Any]
    ) -> Dict[str, SpacingToken]:
        """Parse spacing tokens from variables data."""
        spacing = {}
        
        if "variables" in variables_data:
            for var_id, var_data in variables_data.get("variables", {}).items():
                if var_data.get("resolvedType") == "FLOAT":
                    name = var_data.get("name", var_id)
                    
                    # Check if it's a spacing variable (by naming convention)
                    if any(keyword in name.lower() for keyword in ["spacing", "space", "gap", "padding", "margin"]):
                        value = var_data.get("valuesByMode", {})
                        
                        if value:
                            spacing_value = next(iter(value.values()))
                            
                            spacing[name] = SpacingToken(
                                name=name,
                                value=float(spacing_value),
                                unit="px",
                                css_variable=f"--spacing-{self._to_css_name(name)}",
                                description=var_data.get("description")
                            )
        
        return spacing

    def _parse_typography_tokens(
        self,
        styles_data: Dict[str, Any]
    ) -> Dict[str, TypographyToken]:
        """Parse typography tokens from styles data."""
        typography = {}
        
        if "styles" in styles_data:
            for style_id, style_data in styles_data.get("styles", {}).items():
                if style_data.get("styleType") == "TEXT":
                    name = style_data.get("name", style_id)
                    text_style = style_data.get("style", {})
                    
                    typography[name] = TypographyToken(
                        name=name,
                        font_family=text_style.get("fontFamily", "sans-serif"),
                        font_size=float(text_style.get("fontSize", 16)),
                        font_weight=str(text_style.get("fontWeight", "400")),
                        line_height=float(text_style.get("lineHeightPx", 1.5)),
                        letter_spacing=float(text_style.get("letterSpacing", 0)),
                        css_variable=f"--typography-{self._to_css_name(name)}",
                        description=style_data.get("description")
                    )
        
        return typography
    
    def _parse_shadow_tokens(
        self,
        styles_data: Dict[str, Any]
    ) -> Dict[str, ShadowToken]:
        """Parse shadow tokens from styles data."""
        shadows = {}
        
        if "styles" in styles_data:
            for style_id, style_data in styles_data.get("styles", {}).items():
                if style_data.get("styleType") == "EFFECT":
                    name = style_data.get("name", style_id)
                    effects = style_data.get("effects", [])
                    
                    for effect in effects:
                        if effect.get("type") == "DROP_SHADOW":
                            offset = effect.get("offset", {})
                            color_value = effect.get("color", {})
                            rgba = self._parse_rgba(color_value)
                            
                            css_value = (
                                f"{offset.get('x', 0)}px "
                                f"{offset.get('y', 0)}px "
                                f"{effect.get('radius', 0)}px "
                                f"{effect.get('spread', 0)}px "
                                f"{rgba.to_rgba_string()}"
                            )
                            
                            shadows[name] = ShadowToken(
                                name=name,
                                offset_x=float(offset.get("x", 0)),
                                offset_y=float(offset.get("y", 0)),
                                blur_radius=float(effect.get("radius", 0)),
                                spread_radius=float(effect.get("spread", 0)),
                                color=rgba,
                                css_value=css_value,
                                description=style_data.get("description")
                            )
                            break  # Only take first shadow effect
        
        return shadows
    
    def _parse_components_from_document(
        self,
        file_data: Dict[str, Any]
    ) -> List[FigmaComponent]:
        """Parse component definitions from the Figma document tree."""
        components = []
        
        # Get component metadata
        component_metadata = file_data.get("components", {})
        component_sets = file_data.get("componentSets", {})
        
        # Traverse the document tree to find component nodes
        document = file_data.get("document", {})
        if document:
            self._find_components_in_node(document, components, component_metadata, component_sets)
        
        logger.debug(f"Found {len(components)} components in document tree")
        return components
    
    def _find_components_in_node(
        self,
        node: Dict[str, Any],
        components: List[FigmaComponent],
        component_metadata: Dict[str, Any],
        component_sets: Dict[str, Any]
    ) -> None:
        """Recursively find component nodes in the document tree."""
        node_type = node.get("type", "")
        node_id = node.get("id", "")
        
        # Check if this is a component or component set
        if node_type in ["COMPONENT", "COMPONENT_SET"]:
            # Get metadata for this component
            metadata = component_metadata.get(node_id, {}) if node_type == "COMPONENT" else component_sets.get(node_id, {})
            
            component = FigmaComponent(
                id=node_id,
                name=node.get("name", node_id),
                type=node_type,
                properties=self._extract_properties(node),
                children=self._parse_children(node.get("children", [])),
                styles=self._parse_styles(node),
                description=metadata.get("description", "")
            )
            
            # Add component set info if applicable
            if node_type == "COMPONENT" and "componentSetId" in metadata:
                component.properties["componentSetId"] = metadata["componentSetId"]
                component.properties["key"] = metadata.get("key", "")
            
            components.append(component)
        
        # Recursively search children
        for child in node.get("children", []):
            self._find_components_in_node(child, components, component_metadata, component_sets)
    
    def _parse_components(
        self,
        components_data: Dict[str, Any]
    ) -> List[FigmaComponent]:
        """Parse component definitions from components data (legacy method)."""
        components = []
        
        if "components" in components_data:
            for comp_id, comp_data in components_data.get("components", {}).items():
                component = FigmaComponent(
                    id=comp_id,
                    name=comp_data.get("name", comp_id),
                    type=comp_data.get("type", "COMPONENT"),
                    properties=self._extract_properties(comp_data),
                    children=self._parse_children(comp_data.get("children", [])),
                    styles=self._parse_styles(comp_data),
                    description=comp_data.get("description")
                )
                components.append(component)
        
        return components
    
    def _parse_children(self, children_data: List[Dict[str, Any]]) -> List[FigmaComponent]:
        """Parse child components recursively."""
        children = []
        
        for child_data in children_data:
            child = FigmaComponent(
                id=child_data.get("id", ""),
                name=child_data.get("name", ""),
                type=child_data.get("type", ""),
                properties=self._extract_properties(child_data),
                children=self._parse_children(child_data.get("children", [])),
                styles=self._parse_styles(child_data)
            )
            children.append(child)
        
        return children
    
    def _extract_properties(self, node_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract relevant properties from a node."""
        properties = {}
        
        # Extract common properties
        if "visible" in node_data:
            properties["visible"] = node_data["visible"]
        if "locked" in node_data:
            properties["locked"] = node_data["locked"]
        if "opacity" in node_data:
            properties["opacity"] = node_data["opacity"]
        if "blendMode" in node_data:
            properties["blendMode"] = node_data["blendMode"]
        
        # Extract size properties
        if "absoluteBoundingBox" in node_data:
            bbox = node_data["absoluteBoundingBox"]
            properties["width"] = bbox.get("width")
            properties["height"] = bbox.get("height")
        
        # Extract text properties
        if "characters" in node_data:
            properties["text"] = node_data["characters"]
        
        # Extract component properties
        if "componentProperties" in node_data:
            properties["componentProperties"] = node_data["componentProperties"]
        
        return properties
    
    def _parse_styles(self, node_data: Dict[str, Any]) -> StyleProperties:
        """Parse style properties from a node."""
        styles = StyleProperties(raw_styles=node_data)
        
        # Parse fills (background color)
        fills = node_data.get("fills", [])
        if fills and fills[0].get("type") == "SOLID":
            color = fills[0].get("color", {})
            rgba = self._parse_rgba(color)
            styles.background_color = rgba.to_hex()
        
        # Parse strokes (border)
        strokes = node_data.get("strokes", [])
        if strokes and strokes[0].get("type") == "SOLID":
            color = strokes[0].get("color", {})
            rgba = self._parse_rgba(color)
            styles.border_color = rgba.to_hex()
            styles.border_width = node_data.get("strokeWeight", 1)
        
        # Parse corner radius
        if "cornerRadius" in node_data:
            styles.border_radius = node_data["cornerRadius"]
        
        # Parse padding (from layout properties)
        if "paddingLeft" in node_data:
            styles.padding = {
                "left": node_data.get("paddingLeft", 0),
                "right": node_data.get("paddingRight", 0),
                "top": node_data.get("paddingTop", 0),
                "bottom": node_data.get("paddingBottom", 0),
            }
        
        # Parse opacity
        if "opacity" in node_data:
            styles.opacity = node_data["opacity"]
        
        return styles
    
    def _parse_rgba(self, color_data: Dict[str, Any]) -> RgbaColor:
        """Parse RGBA color from Figma color data."""
        # Figma colors are in 0-1 range, convert to 0-255
        return RgbaColor(
            r=color_data.get("r", 0) * 255,
            g=color_data.get("g", 0) * 255,
            b=color_data.get("b", 0) * 255,
            a=color_data.get("a", 1.0)
        )
    
    def _to_css_name(self, name: str) -> str:
        """Convert a name to CSS-friendly format."""
        return name.lower().replace(" ", "-").replace("/", "-").replace("_", "-")

    def _validate_design_data(self, design_data: DesignData) -> None:
        """
        Validate that extracted design data has required properties.
        
        Args:
            design_data: Design data to validate
            
        Raises:
            ValidationError: If validation fails
        """
        errors = []
        
        # Validate file information
        if not design_data.file_id:
            errors.append("Missing file_id")
        if not design_data.file_name:
            errors.append("Missing file_name")
        
        # Validate tokens
        if not design_data.tokens:
            errors.append("Missing design tokens")
        
        # Validate components
        if not design_data.components:
            logger.warning("No components found in design data")
        
        # Validate individual components
        for i, component in enumerate(design_data.components):
            if not component.id:
                errors.append(f"Component {i} missing id")
            if not component.name:
                errors.append(f"Component {i} missing name")
            if not component.type:
                errors.append(f"Component {i} missing type")
        
        if errors:
            raise ValidationError(
                "Design data validation failed:\n" + "\n".join(f"  - {e}" for e in errors)
            )
        
        logger.debug("Design data validation passed")
    
    async def _save_to_cache(self, design_data: DesignData) -> None:
        """Save design data to cache."""
        try:
            cache_file = self.cache_dir / f"{design_data.file_id}.json"
            
            # Convert to dictionary
            data_dict = design_data.to_dict()
            
            # Write to file
            async with aiofiles.open(cache_file, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(data_dict, indent=2))
            
            logger.debug(f"Design data cached to {cache_file}")
            
        except Exception as e:
            logger.warning(f"Failed to cache design data: {str(e)}")
    
    async def _load_from_cache(self, figma_file_id: str) -> Optional[DesignData]:
        """Load design data from cache if available."""
        try:
            cache_file = self.cache_dir / f"{figma_file_id}.json"
            
            if not cache_file.exists():
                return None
            
            # Read from file
            async with aiofiles.open(cache_file, 'r', encoding='utf-8') as f:
                content = await f.read()
                _ = json.loads(content)
            
            # Reconstruct design data (simplified - would need full reconstruction)
            logger.debug(f"Loaded design data from cache: {cache_file}")
            
            # For now, return None to force fresh extraction
            # Full cache reconstruction would require more complex deserialization
            return None
            
        except Exception as e:
            logger.warning(f"Failed to load from cache: {str(e)}")
            return None
